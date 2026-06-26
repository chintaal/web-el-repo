/**
 * Tree Store — the ONE centralized, durable state for the knowledge-tree cutter.
 *
 * Holds the parsed KnowledgeTree for the active book and exposes the full set
 * of editing operations (rename / exclude / delete / re-parent / merge / split,
 * plus content-block create/edit/move/delete and multi-select bulk ops). The
 * whole tree is the editable document: mutations clone → patch → recount →
 * mark dirty → persist (debounced or flushed) with an undo stack.
 *
 * Durability (so a reload/crash never loses work — see treeStore notes):
 *  - structural edits (add/draw/delete/reparent/split/merge/bbox) FLUSH a save
 *    immediately; text edits use a short debounce.
 *  - every mutation mirrors the tree into a localStorage draft; load() restores
 *    a dirtier draft over the server copy.
 *  - save() coalesces concurrent saves and auto-recovers from 409 version
 *    conflicts (refetch version → re-PUT the client's tree, last-writer-wins).
 *
 * Backend: parseTree / getTree / saveTree / draftCutsFromTree in api/client.ts.
 */
import { writable, get } from 'svelte/store';
import type {
	KnowledgeTree, TreeNode, TreeContentBlock, TreeBlockOverlay, DeckPrefs, HeadingExample
} from '$lib/api/types';
import { apiClient, type APIClientError } from '$lib/api/client';

export type SaveState = 'idle' | 'saving' | 'saved' | 'recovering' | 'offline-draft' | 'error';

export interface TreeStoreState {
	bookId: number | null;
	tree: KnowledgeTree | null;
	selectedNodeId: string | null;
	selectedBlockId: string | null;
	/** Multi-select set (marquee / shift-click). Always contains selectedBlockId when set. */
	selectedBlockIds: Set<string>;
	expanded: Set<string>;
	scopeWholeBook: boolean;
	loading: boolean;
	parsing: boolean;
	saving: boolean;
	saveState: SaveState;
	dirty: boolean;
	error: string;
	focus: { page: number | null; y: number; nonce: number };
}

const SAVE_DEBOUNCE_MS = 400;
const MAX_UNDO = 30;
const MAX_CONFLICT_RETRIES = 2;

function clone<T>(v: T): T {
	return JSON.parse(JSON.stringify(v));
}

function blockY(b: TreeContentBlock): number {
	return Array.isArray(b.bbox) ? b.bbox[1] : 0;
}

// ── Local-draft cache ─────────────────────────────────────────────────────
const DRAFT_KEY = (bookId: number) => `tb:treeDraft:${bookId}`;

interface DraftRecord { bookId: number; tree: KnowledgeTree; version: number; dirty: boolean; ts: number; }

function persistDraft(s: TreeStoreState) {
	if (typeof localStorage === 'undefined' || !s.tree || s.bookId == null) return;
	try {
		const rec: DraftRecord = {
			bookId: s.bookId, tree: s.tree, version: s.tree.version ?? 0, dirty: s.dirty, ts: Date.now(),
		};
		localStorage.setItem(DRAFT_KEY(s.bookId), JSON.stringify(rec));
	} catch { /* quota / serialization — non-fatal */ }
}

function readDraft(bookId: number): DraftRecord | null {
	if (typeof localStorage === 'undefined') return null;
	try {
		const raw = localStorage.getItem(DRAFT_KEY(bookId));
		return raw ? (JSON.parse(raw) as DraftRecord) : null;
	} catch { return null; }
}

function clearDraft(bookId: number | null) {
	if (typeof localStorage === 'undefined' || bookId == null) return;
	try { localStorage.removeItem(DRAFT_KEY(bookId)); } catch { /* noop */ }
}

function createTreeStore() {
	const blank: TreeStoreState = {
		bookId: null,
		tree: null,
		selectedNodeId: null,
		selectedBlockId: null,
		selectedBlockIds: new Set(),
		expanded: new Set(),
		scopeWholeBook: false,
		loading: false,
		parsing: false,
		saving: false,
		saveState: 'idle',
		dirty: false,
		error: '',
		focus: { page: null, y: 0, nonce: 0 },
	};

	const { subscribe, set, update } = writable<TreeStoreState>(blank);

	let undoStack: KnowledgeTree[] = [];
	let redoStack: KnowledgeTree[] = [];
	let saveTimer: ReturnType<typeof setTimeout> | null = null;
	let inFlight = false;
	let currentRevision = 0; // bumped on each mutate
	let savedRevision = 0;   // revision confirmed persisted

	// ── Loading ───────────────────────────────────────────────────────────

	function init(bookId: number) {
		set({ ...blank, selectedBlockIds: new Set(), expanded: new Set(), bookId });
		undoStack = [];
		redoStack = [];
		currentRevision = 0;
		savedRevision = 0;
	}

	async function load() {
		const { bookId } = get({ subscribe });
		if (bookId == null) return;
		update((s) => ({ ...s, loading: true, error: '' }));
		try {
			const server = await apiClient.getTree(bookId);
			const draft = readDraft(bookId);
			// Restore unsaved local work when the draft is at least as new as the server.
			if (draft?.dirty && draft.tree && (server == null || (draft.version ?? 0) >= (server.version ?? 0))) {
				currentRevision += 1; // keep it ahead of savedRevision so it persists
				update((s) => ({
					...s, tree: draft.tree, loading: false, dirty: true, saveState: 'offline-draft',
					expanded: defaultExpanded(draft.tree),
				}));
				scheduleSave();
				return;
			}
			clearDraft(bookId);
			update((s) => ({
				...s, tree: server, loading: false, dirty: false,
				saveState: server ? 'saved' : 'idle',
				expanded: defaultExpanded(server),
			}));
		} catch (err) {
			update((s) => ({ ...s, loading: false, error: errMsg(err) }));
		}
	}

	async function parse(force = false) {
		const { bookId } = get({ subscribe });
		if (bookId == null) return;
		update((s) => ({ ...s, parsing: true, error: '' }));
		try {
			const tree = await apiClient.parseTree(bookId, force);
			undoStack = [];
			redoStack = [];
			currentRevision = 0;
			savedRevision = 0;
			clearDraft(bookId);
			update((s) => ({
				...s, tree, parsing: false, dirty: false, saveState: 'saved',
				expanded: defaultExpanded(tree),
			}));
		} catch (err) {
			update((s) => ({ ...s, parsing: false, error: errMsg(err) }));
		}
	}

	function defaultExpanded(tree: KnowledgeTree | null): Set<string> {
		const ids = new Set<string>();
		if (!tree?.root) return ids;
		ids.add(tree.root.node_id);
		for (const c of tree.root.children) ids.add(c.node_id);
		return ids;
	}

	// ── Selection / navigation ─────────────────────────────────────────────
	// `focus` controls whether the canvas viewport scrolls. Canvas-originated
	// selection passes focus=false so clicking a block never yanks the page.

	function selectNode(nodeId: string, focus = true) {
		update((s) => ({ ...s, selectedNodeId: nodeId, selectedBlockId: null, selectedBlockIds: new Set() }));
		if (!focus) return;
		const node = findNode(get({ subscribe }).tree, nodeId);
		if (node) focusAt(node.page_start, node.y_start);
	}

	function selectBlock(nodeId: string, blockId: string, focus = true) {
		update((s) => ({
			...s, selectedNodeId: nodeId, selectedBlockId: blockId,
			selectedBlockIds: new Set([blockId]),
		}));
		if (!focus) return;
		const block = findNode(get({ subscribe }).tree, nodeId)?.content_blocks
			.find((b) => b.block_id === blockId);
		if (block) focusAt(block.page_index, blockY(block));
	}

	// Multi-select (marquee / shift-click / arrow nudge group)
	function setSelection(ids: string[]) {
		update((s) => ({
			...s, selectedBlockIds: new Set(ids),
			selectedBlockId: ids.length ? ids[ids.length - 1] : null,
			selectedNodeId: ids.length ? (findBlockOwner(s.tree, ids[ids.length - 1])?.node_id ?? s.selectedNodeId) : s.selectedNodeId,
		}));
	}

	function toggleSelection(id: string) {
		update((s) => {
			const next = new Set(s.selectedBlockIds);
			next.has(id) ? next.delete(id) : next.add(id);
			const last = [...next].pop() ?? null;
			return { ...s, selectedBlockIds: next, selectedBlockId: last };
		});
	}

	function clearSelection() {
		update((s) => ({ ...s, selectedBlockIds: new Set(), selectedBlockId: null }));
	}

	function focusAt(page: number | null, y: number) {
		update((s) => ({ ...s, focus: { page, y, nonce: s.focus.nonce + 1 } }));
	}

	function toggleExpand(nodeId: string) {
		update((s) => {
			const next = new Set(s.expanded);
			next.has(nodeId) ? next.delete(nodeId) : next.add(nodeId);
			return { ...s, expanded: next };
		});
	}

	function expandAll() {
		update((s) => {
			const next = new Set<string>();
			if (s.tree) walk(s.tree.root, (n) => next.add(n.node_id));
			return { ...s, expanded: next };
		});
	}

	function collapseAll() {
		update((s) => ({ ...s, expanded: s.tree ? new Set([s.tree.root.node_id]) : new Set() }));
	}

	function toggleScope() {
		update((s) => ({ ...s, scopeWholeBook: !s.scopeWholeBook }));
	}

	// ── Mutations ────────────────────────────────────────────────────────────
	// flush=true persists immediately (structural edits); otherwise debounced.

	function mutate(fn: (tree: KnowledgeTree) => void, opts: { flush?: boolean } = {}) {
		let changed = false;
		let snapshot: TreeStoreState | null = null;
		update((s) => {
			if (!s.tree) return s;
			pushUndo(s.tree);
			const next = clone(s.tree);
			fn(next);
			recount(next);
			changed = true;
			const ns = { ...s, tree: next, dirty: true, saveState: 'saving' as SaveState };
			snapshot = ns;
			return ns;
		});
		if (!changed) return;
		currentRevision += 1;
		if (snapshot) persistDraft(snapshot);
		if (opts.flush) void flushSave();
		else scheduleSave();
	}

	function rename(nodeId: string, title: string) {
		mutate((t) => { const n = findNode(t, nodeId); if (n) n.title = title; });
	}

	function setExcluded(nodeId: string, excluded: boolean) {
		mutate((t) => {
			const n = findNode(t, nodeId);
			if (n) walk(n, (d) => { d.excluded = excluded; d.matter = excluded ? (d.matter === 'body' ? 'front' : d.matter) : 'body'; });
		}, { flush: true });
	}

	function deleteNode(nodeId: string) {
		mutate((t) => {
			const parent = findParent(t.root, nodeId);
			if (parent) parent.children = parent.children.filter((c) => c.node_id !== nodeId);
		}, { flush: true });
		update((s) => ({ ...s, selectedNodeId: null }));
	}

	/** Move a node to become a child of newParentId (re-parent / promote / demote). */
	function reparent(nodeId: string, newParentId: string, index?: number) {
		mutate((t) => {
			if (nodeId === newParentId) return;
			const node = findNode(t, nodeId);
			const newParent = findNode(t, newParentId);
			if (!node || !newParent) return;
			if (isDescendant(node, newParentId)) return; // can't move into own subtree
			const oldParent = findParent(t.root, nodeId);
			if (!oldParent) return;
			oldParent.children = oldParent.children.filter((c) => c.node_id !== nodeId);
			const at = index == null ? newParent.children.length : index;
			newParent.children.splice(at, 0, node);
			relevel(newParent, node);
		}, { flush: true });
	}

	/** Merge a node's content + children up into its previous sibling. */
	function mergeWithPrev(nodeId: string) {
		mutate((t) => {
			const parent = findParent(t.root, nodeId);
			if (!parent) return;
			const i = parent.children.findIndex((c) => c.node_id === nodeId);
			if (i <= 0) return;
			const prev = parent.children[i - 1];
			const node = parent.children[i];
			prev.content_blocks.push(...node.content_blocks);
			prev.children.push(...node.children);
			prev.page_end = Math.max(prev.page_end, node.page_end);
			parent.children.splice(i, 1);
		}, { flush: true });
	}

	/** Split a node at a block: a new sibling takes that block and everything after it. */
	function splitAtBlock(nodeId: string, blockId: string, newTitle = 'New section') {
		mutate((t) => {
			const parent = findParent(t.root, nodeId);
			const node = findNode(t, nodeId);
			if (!parent || !node) return;
			const ordered = orderedBlocks(node);
			const idx = ordered.findIndex((b) => b.block_id === blockId);
			if (idx < 0) return;
			const movedIds = new Set(ordered.slice(idx).map((b) => b.block_id));
			const moved = node.content_blocks.filter((b) => movedIds.has(b.block_id));
			node.content_blocks = node.content_blocks.filter((b) => !movedIds.has(b.block_id));
			const block = ordered[idx];
			const newNode: TreeNode = {
				node_id: 'n' + Math.random().toString(36).slice(2, 12),
				type: node.type,
				level: node.level,
				title: newTitle,
				number: '',
				page_start: block.page_index,
				page_end: node.page_end,
				y_start: blockY(block),
				confidence: 1,
				source: 'manual-split',
				excluded: node.excluded,
				matter: node.matter,
				content_blocks: moved,
				children: [],
			};
			node.page_end = block.page_index;
			const at = parent.children.findIndex((c) => c.node_id === nodeId) + 1;
			parent.children.splice(at, 0, newNode);
		}, { flush: true });
	}

	// ── content-block edits ────────────────────────────────────────────────

	function updateBlock(nodeId: string, blockId: string, patch: Partial<TreeContentBlock>) {
		// Text-only edits debounce; structural (bbox/role/testable/...) flush.
		const keys = Object.keys(patch);
		const textOnly = keys.length === 1 && keys[0] === 'text';
		mutate((t) => {
			const n = findNode(t, nodeId);
			const b = n?.content_blocks.find((x) => x.block_id === blockId);
			if (b) Object.assign(b, patch);
		}, { flush: !textOnly });
	}

	function deleteBlock(nodeId: string, blockId: string) {
		mutate((t) => {
			const n = findNode(t, nodeId);
			if (n) n.content_blocks = n.content_blocks.filter((b) => b.block_id !== blockId);
		}, { flush: true });
		update((s) => {
			const ids = new Set(s.selectedBlockIds); ids.delete(blockId);
			return { ...s, selectedBlockIds: ids, selectedBlockId: s.selectedBlockId === blockId ? null : s.selectedBlockId };
		});
	}

	/** Move a content block from one node to another (boundary adjustment). */
	function moveBlock(fromNodeId: string, blockId: string, toNodeId: string) {
		mutate((t) => {
			const from = findNode(t, fromNodeId);
			const to = findNode(t, toNodeId);
			if (!from || !to) return;
			const i = from.content_blocks.findIndex((b) => b.block_id === blockId);
			if (i < 0) return;
			const [b] = from.content_blocks.splice(i, 1);
			to.content_blocks.push(b); // canonical array stays append-only; order is derived
		}, { flush: true });
	}

	function addBlock(nodeId: string, block: TreeContentBlock) {
		mutate((t) => {
			const n = findNode(t, nodeId);
			if (!n) return;
			if (block.order == null || block.order === 0) {
				block.order = nextOrder(n);
			}
			n.content_blocks.push(block); // append-only — never re-sort the canonical array
		}, { flush: true });
	}

	/**
	 * Create a block from a canvas draw. Picks the owning node by the draw point
	 * (preferring the currently-selected node when the page is in its range) so
	 * the block never "disappears" when you switch nodes.
	 */
	function addDrawnBlock(pageNumber: number, bbox: [number, number, number, number], partial: Partial<TreeContentBlock> = {}): string | null {
		const s = get({ subscribe });
		if (!s.tree) return null;
		const sel = findNode(s.tree, s.selectedNodeId ?? '');
		const owner =
			(sel && pageNumber >= sel.page_start && pageNumber <= sel.page_end) ? sel
			: (findNodeAt(s.tree, pageNumber, bbox[1]) ?? sel ?? s.tree.root);
		const block: TreeContentBlock = {
			block_id: 'b' + Math.random().toString(36).slice(2, 12),
			role: 'paragraph',
			text: '',
			page_index: pageNumber,
			bbox,
			order: 0,
			testable: true,
			...partial,
		};
		addBlock(owner.node_id, block);
		// select WITHOUT focus — adding on the canvas must not scroll the viewport
		selectBlock(owner.node_id, block.block_id, false);
		return block.block_id;
	}

	// ── Bulk (multi-select) ops ──────────────────────────────────────────────

	function deleteBlocks(ids: string[]) {
		const idset = new Set(ids);
		mutate((t) => {
			walk(t.root, (n) => { n.content_blocks = n.content_blocks.filter((b) => !idset.has(b.block_id)); });
		}, { flush: true });
		update((s) => ({ ...s, selectedBlockIds: new Set(), selectedBlockId: null }));
	}

	function setBlocksRole(ids: string[], role: string) {
		const idset = new Set(ids);
		mutate((t) => {
			walk(t.root, (n) => { for (const b of n.content_blocks) if (idset.has(b.block_id)) b.role = role; });
		}, { flush: true });
	}

	/** Translate a set of blocks by (dx,dy) in normalized page coords (arrow-nudge / drag-group). */
	function nudgeBlocks(ids: string[], dx: number, dy: number) {
		const idset = new Set(ids);
		mutate((t) => {
			walk(t.root, (n) => {
				for (const b of n.content_blocks) {
					if (!idset.has(b.block_id) || !Array.isArray(b.bbox)) continue;
					const [x0, y0, x1, y1] = b.bbox;
					const w = x1 - x0, h = y1 - y0;
					const nx0 = Math.max(0, Math.min(1 - w, x0 + dx));
					const ny0 = Math.max(0, Math.min(1 - h, y0 + dy));
					b.bbox = [nx0, ny0, nx0 + w, ny0 + h];
				}
			});
		}, { flush: true });
	}

	// ── Undo / redo ──────────────────────────────────────────────────────────

	function pushUndo(tree: KnowledgeTree) {
		undoStack.push(clone(tree));
		if (undoStack.length > MAX_UNDO) undoStack.shift();
		redoStack = [];
	}

	function undo() {
		update((s) => {
			if (!undoStack.length || !s.tree) return s;
			redoStack.push(clone(s.tree));
			const prev = undoStack.pop()!;
			const ns = { ...s, tree: prev, dirty: true, saveState: 'saving' as SaveState };
			persistDraft(ns);
			return ns;
		});
		currentRevision += 1;
		void flushSave();
	}

	function redo() {
		update((s) => {
			if (!redoStack.length || !s.tree) return s;
			undoStack.push(clone(s.tree));
			const next = redoStack.pop()!;
			const ns = { ...s, tree: next, dirty: true, saveState: 'saving' as SaveState };
			persistDraft(ns);
			return ns;
		});
		currentRevision += 1;
		void flushSave();
	}

	// ── Saving ─────────────────────────────────────────────────────────────────

	function scheduleSave() {
		if (saveTimer) clearTimeout(saveTimer);
		saveTimer = setTimeout(() => { saveTimer = null; void save(); }, SAVE_DEBOUNCE_MS);
	}

	async function flushSave() {
		if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
		await save();
	}

	async function save(attempt = 0): Promise<void> {
		const s = get({ subscribe });
		if (!s.tree || s.bookId == null || !s.dirty) return;
		if (inFlight) return; // a save is running; the post-save catch-up will reissue
		const rev = currentRevision;
		inFlight = true;
		update((st) => ({ ...st, saving: true, saveState: 'saving', error: '' }));
		try {
			const saved = await apiClient.saveTree(s.bookId, s.tree, s.tree.version ?? null);
			savedRevision = rev;
			const clean = currentRevision === savedRevision;
			update((st) => {
				const tree = st.tree ? { ...st.tree, version: saved?.version ?? st.tree.version } : st.tree;
				const ns = {
					...st, saving: false, dirty: !clean,
					saveState: (clean ? 'saved' : 'saving') as SaveState, tree,
				};
				if (clean) clearDraft(s.bookId); else persistDraft(ns);
				return ns;
			});
			inFlight = false;
			if (currentRevision !== savedRevision) await save(); // persist edits made mid-save
		} catch (err) {
			inFlight = false;
			const status = (err as APIClientError)?.status;
			if (status === 409 && attempt < MAX_CONFLICT_RETRIES) {
				await recoverConflict(attempt);
			} else {
				update((st) => ({ ...st, saving: false, saveState: 'error', error: errMsg(err) }));
			}
		}
	}

	/** Version conflict: adopt the server's version and re-PUT our tree (client wins, never loses edits). */
	async function recoverConflict(attempt: number) {
		const s = get({ subscribe });
		if (s.bookId == null) return;
		update((st) => ({ ...st, saveState: 'recovering' }));
		try {
			const server = await apiClient.getTree(s.bookId);
			update((st) => ({
				...st, tree: st.tree ? { ...st.tree, version: server?.version ?? null } : st.tree,
			}));
			await save(attempt + 1);
		} catch (err) {
			update((st) => ({ ...st, saving: false, saveState: 'error', error: errMsg(err) }));
		}
	}

	// ── Deck builder (Phase 2) ────────────────────────────────────────────────
	// All three flush first so the server tree matches the editor before it
	// drafts cuts / projects a plan / builds the deck.

	async function generateDraftCuts(prefs?: DeckPrefs | null, replace = true) {
		const { bookId } = get({ subscribe });
		if (bookId == null) return null;
		await flushSave();
		return apiClient.draftCutsFromTree(bookId, prefs ?? null, replace);
	}

	async function deckPlan(prefs?: DeckPrefs | null) {
		const { bookId } = get({ subscribe });
		if (bookId == null) return null;
		await flushSave();
		return apiClient.treeDeckPlan(bookId, prefs ?? null);
	}

	async function generateDeck(prefs?: DeckPrefs | null) {
		const { bookId } = get({ subscribe });
		if (bookId == null) return null;
		await flushSave();
		return apiClient.generateTreeDeck(bookId, prefs ?? null);
	}

	// ── Phase 3: teach-by-example detection + opt-in AI fronts ────────────────

	/** Guided re-parse from marked example headings — REPLACES the tree (like parse). */
	async function assistDetect(examples: HeadingExample[]) {
		const { bookId } = get({ subscribe });
		if (bookId == null || !examples.length) return;
		update((s) => ({ ...s, parsing: true, error: '' }));
		try {
			const tree = await apiClient.assistDetectTree(bookId, examples);
			undoStack = [];
			redoStack = [];
			currentRevision = 0;
			savedRevision = 0;
			clearDraft(bookId);
			update((s) => ({
				...s, tree, parsing: false, dirty: false, saveState: 'saved',
				expanded: defaultExpanded(tree),
				selectedNodeId: null, selectedBlockId: null, selectedBlockIds: new Set(),
			}));
		} catch (err) {
			update((s) => ({ ...s, parsing: false, error: errMsg(err) }));
		}
	}

	/** Write AI-generated front cues onto blocks in a single mutation. */
	function applyAiFronts(fronts: Record<string, string>) {
		const ids = new Set(Object.keys(fronts));
		if (!ids.size) return;
		mutate((t) => {
			walk(t.root, (n) => {
				for (const b of n.content_blocks) {
					if (ids.has(b.block_id)) b.suggested_prompt = fronts[b.block_id];
				}
			});
		}, { flush: true });
	}

	/** Opt-in: generate AI pretesting fronts (server) then apply them to the tree. */
	async function generateAiFronts(blockIds?: string[] | null) {
		const { bookId } = get({ subscribe });
		if (bookId == null) return null;
		await flushSave();
		const res = await apiClient.aiFronts(bookId, blockIds ?? null);
		if (res?.fronts) applyAiFronts(res.fronts);
		return res;
	}

	function reset() {
		if (saveTimer) clearTimeout(saveTimer);
		saveTimer = null;
		inFlight = false;
		undoStack = [];
		redoStack = [];
		set(blank);
	}

	return {
		subscribe,
		init, load, parse, save, flushSave,
		selectNode, selectBlock, setSelection, toggleSelection, clearSelection, focusAt,
		toggleExpand, expandAll, collapseAll, toggleScope,
		rename, setExcluded, deleteNode, reparent, mergeWithPrev, splitAtBlock,
		updateBlock, deleteBlock, moveBlock, addBlock, addDrawnBlock,
		deleteBlocks, setBlocksRole, nudgeBlocks,
		undo, redo, generateDraftCuts, deckPlan, generateDeck,
		assistDetect, generateAiFronts, reset,
	};
}

// ── Tree helpers (exported for components) ───────────────────────────────────

export function walk(node: TreeNode, fn: (n: TreeNode) => void) {
	fn(node);
	for (const c of node.children) walk(c, fn);
}

export function findNode(tree: KnowledgeTree | null, nodeId: string): TreeNode | null {
	if (!tree?.root) return null;
	let found: TreeNode | null = null;
	walk(tree.root, (n) => { if (n.node_id === nodeId) found = n; });
	return found;
}

export function findParent(root: TreeNode, nodeId: string): TreeNode | null {
	let parent: TreeNode | null = null;
	walk(root, (n) => { if (n.children.some((c) => c.node_id === nodeId)) parent = n; });
	return parent;
}

export function findBlockOwner(tree: KnowledgeTree | null, blockId: string): TreeNode | null {
	if (!tree?.root) return null;
	let owner: TreeNode | null = null;
	walk(tree.root, (n) => { if (n.content_blocks.some((b) => b.block_id === blockId)) owner = n; });
	return owner;
}

/**
 * Find the most specific node whose span contains (page, y). Used to attach
 * canvas-drawn blocks to the right node. Document order = DFS; a node "starts"
 * at (page_start, y_start) and owns content until the next node begins.
 */
export function findNodeAt(tree: KnowledgeTree | null, page: number, y: number): TreeNode | null {
	if (!tree?.root) return null;
	const flat: TreeNode[] = [];
	walk(tree.root, (n) => { if (n !== tree.root) flat.push(n); });
	flat.sort((a, b) => a.page_start - b.page_start || a.y_start - b.y_start);
	let best: TreeNode | null = null;
	for (const n of flat) {
		const startsBefore = n.page_start < page || (n.page_start === page && n.y_start <= y);
		if (startsBefore && n.page_end >= page) best = n;
		else if (n.page_start > page) break;
	}
	return best ?? tree.root;
}

function isDescendant(node: TreeNode, candidateId: string): boolean {
	let yes = false;
	walk(node, (n) => { if (n.node_id === candidateId) yes = true; });
	return yes;
}

function relevel(parent: TreeNode, node: TreeNode) {
	const base = parent.level < 0 ? 0 : parent.level + 1;
	const delta = base - node.level;
	if (delta === 0) return;
	walk(node, (n) => { n.level = Math.max(0, Math.min(4, n.level + delta)); });
}

/** Next monotonic order value for a node's blocks (so new blocks never collide at 0). */
function nextOrder(node: TreeNode): number {
	let max = -1;
	for (const b of node.content_blocks) if (typeof b.order === 'number' && b.order > max) max = b.order;
	return max + 1;
}

/** Read-time ordering by document position (page, y) — the canonical array stays append-only. */
export function orderedBlocks(node: TreeNode): TreeContentBlock[] {
	return [...node.content_blocks].sort((a, b) => a.page_index - b.page_index || blockY(a) - blockY(b));
}

/** Recompute node/block/figure counts after an edit (server recomputes too). */
function recount(tree: KnowledgeTree) {
	let nodes = 0, blocks = 0, figures = 0;
	if (!tree.root) { tree.node_count = 0; tree.block_count = 0; tree.figure_count = 0; return; }
	walk(tree.root, (n) => {
		if (n !== tree.root) nodes += 1;
		blocks += n.content_blocks.length;
		figures += n.content_blocks.filter((b) => b.role === 'figure').length;
	});
	tree.node_count = nodes;
	tree.block_count = blocks;
	tree.figure_count = figures;
}

/** Flatten a node's (and optionally descendants') content blocks into overlays. */
export function nodeOverlays(node: TreeNode | null, includeDescendants = false): TreeBlockOverlay[] {
	if (!node) return [];
	const out: TreeBlockOverlay[] = [];
	const collect = (n: TreeNode) => {
		for (const b of orderedBlocks(n)) {
			const bb = Array.isArray(b.bbox) ? b.bbox : [0, 0, 0, 0];
			out.push({
				id: b.block_id,
				page_number: b.page_index,
				x: bb[0], y: bb[1], width: bb[2] - bb[0], height: bb[3] - bb[1],
				role: b.role,
				label: b.caption_number ?? undefined,
			});
		}
		if (includeDescendants) for (const c of n.children) collect(c);
	};
	collect(node);
	return out;
}

function errMsg(err: unknown): string {
	return err instanceof Error ? err.message : String(err);
}

export const treeStore = createTreeStore();
