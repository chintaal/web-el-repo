/**
 * Book Workspace Store
 * ====================
 * The central state store for everything that happens inside an open book's
 * workspace. This is the most complex store in the application.
 *
 * What it manages:
 *   - The current book detail and metadata
 *   - The chapter tree (hierarchy of detected/manual chapters)
 *   - Chapter statistics (page counts, card counts)
 *   - The active pipeline step (detect → split → cuts → auto-detect → export)
 *   - The active chapter being previewed or edited
 *   - Export configuration (deck name, chapter selection, hierarchy mode)
 *   - Per-preview scroll/page position memory (restored when switching chapters)
 *
 * Pipeline Steps (in order):
 *   detect      — Run chapter detection to discover the book's structure
 *   split       — Confirm/adjust chapter boundaries, split the PDF
 *   cuts        — Manually draw or manage card cut regions
 *   auto-detect — Run the AutoCutter to propose card regions automatically
 *   export      — Generate and download the Anki .apkg deck
 *
 * Key actions exported:
 *   `workspace.load(bookId)`        — Initialize for a new book
 *   `workspace.setStep(step)`       — Navigate to a pipeline step
 *   `workspace.loadTree()`          — Refresh the chapter tree from API
 *   `workspace.exportDeck(config)`  — Trigger Anki deck download
 *
 * Related files:
 *   - frontend/src/routes/tb/books/[id]/+page.svelte \u2014 main consumer of this store
 *   - frontend/src/lib/tb/stores/cutStore.ts         \u2014 companion store for cut data
 *   - frontend/src/lib/api/client.ts                 \u2014 API calls used in actions
 *   - frontend/src/lib/stores/toast.ts               \u2014 used for error/success messages
 */
import { writable, derived } from 'svelte/store';
import type { BookDetail, ChapterTreeNode, ChapterStats, Cut } from '$lib/api/client';
import { apiClient } from '$lib/api/client';
import { triggerBlobDownload } from '$lib/utils/file-download';
import { toast } from '$lib/stores/toast';
import { cutStore } from '$lib/tb/stores/cutStore';

// ── Types ─────────────────────────────────────────────────────────────────────

export type PipelineStep = 'detect' | 'split' | 'cuts' | 'auto-detect' | 'export';
export type HierarchyMode = 'flat' | 'by_chapter' | 'by_section';
export type PreviewMode = 'merged' | 'isolated';

export interface ExportConfig {
	hierarchyMode: HierarchyMode;
	deckName: string;
	chapterIds: number[];
}

/** Per-chapter inclusion/state snapshot for fast lookup. */
export interface ChapterInclusion {
	included: boolean;
	excluded: boolean;
	split: boolean;
	level: number;
	reason?: string;
}

export interface WorkspaceState {
	book: BookDetail | null;
	tree: ChapterTreeNode[];
	stats: ChapterStats | null;
	cuts: Cut[];
	activeChapterId: number | null;
	readingChapterId: number | null;
	previewMode: PreviewMode;
	previewMemory: Record<string, PreviewMemoryEntry>;
	pipelineStep: PipelineStep;
	exportConfig: ExportConfig;
	loading: boolean;
	error: string;
}

export interface ChapterProcessingUnit {
	id: number;
	root: ChapterTreeNode;
	members: ChapterTreeNode[];
	includedPages: number;
}

export interface ChapterPreviewTarget {
	unit: ChapterProcessingUnit;
	focusNode: ChapterTreeNode;
}

export interface PreviewMemoryEntry {
	scrollTop: number;
	pageNumber: number | null;
}

export interface DocumentGraph {
	nodesById: Record<number, ChapterTreeNode>;
	unitRootById: Record<number, number | null>;
	pageToIncludedNodeId: Record<number, number | null>;
	pageToUnitRootId: Record<number, number | null>;
}

export interface DocumentPreviewScope {
	key: string;
	mode: PreviewMode;
	scopeNode: ChapterTreeNode;
	unit: ChapterProcessingUnit;
	focusNode: ChapterTreeNode;
	targetPage: number | null;
	pageNumbers: number[];
	sections: ChapterTreeNode[];
	includedPages: number;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

export function flatTree(nodes: ChapterTreeNode[]): ChapterTreeNode[] {
	const result: ChapterTreeNode[] = [];
	for (const node of nodes) {
		result.push(node);
		if (node.children?.length) result.push(...flatTree(node.children));
	}
	return result;
}

function detectInitialStep(tree: ChapterTreeNode[], cuts: Cut[]): PipelineStep {
	const hasSplit = getProcessingUnits(tree).some((unit) => unit.root.status === 'split');
	if (cuts.length > 0) return 'export';
	if (hasSplit) return 'cuts';
	if (tree.length > 0) return 'split';
	return 'detect';
}

/** Mark every node in the subtree with the given excluded state. */
function cascadeExcluded(
	nodes: ChapterTreeNode[],
	excluded: boolean,
	reason?: string
): ChapterTreeNode[] {
	return nodes.map((node) => ({
		...node,
		excluded,
		exclusion_reason: excluded ? (reason ?? node.exclusion_reason) : undefined,
		children: cascadeExcluded(node.children ?? [], excluded, reason)
	}));
}

/** Set a direct excluded state on target nodes and cascade through their descendants. */
function setExcludedInTree(
	nodes: ChapterTreeNode[],
	targetIds: Set<number>,
	excluded: boolean,
	reason?: string
): ChapterTreeNode[] {
	return nodes.map((node) => {
		if (targetIds.has(node.id)) {
			return {
				...node,
				excluded,
				exclusion_reason: excluded ? (reason ?? node.exclusion_reason) : undefined,
				children: cascadeExcluded(node.children ?? [], excluded, reason)
			};
		}
		return {
			...node,
			children: setExcludedInTree(node.children ?? [], targetIds, excluded, reason)
		};
	});
}

/** Replace the inclusion map so only selected chapter subtrees stay included. */
function setIncludedOnlyInTree(
	nodes: ChapterTreeNode[],
	includedIds: Set<number>,
	parentIncluded = false
): ChapterTreeNode[] {
	return nodes.map((node) => {
		const included = parentIncluded || includedIds.has(node.id);
		return {
			...node,
			excluded: !included,
			exclusion_reason: included ? undefined : 'manual',
			children: setIncludedOnlyInTree(node.children ?? [], includedIds, included)
		};
	});
}

/** Collect all descendant IDs (not including the node itself). */
export function getDescendantIds(nodes: ChapterTreeNode[], parentId: number): number[] {
	for (const node of nodes) {
		if (node.id === parentId) {
			return flatTree(node.children ?? []).map((child) => child.id);
		}
		const found = getDescendantIds(node.children ?? [], parentId);
		if (found.length > 0) return found;
	}
	return [];
}

export function findChapterById(
	nodes: ChapterTreeNode[],
	chapterId: number | null
): ChapterTreeNode | null {
	if (chapterId == null) return null;
	for (const node of nodes) {
		if (node.id === chapterId) return node;
		const found = findChapterById(node.children ?? [], chapterId);
		if (found) return found;
	}
	return null;
}

function collectIncludedMembers(node: ChapterTreeNode): ChapterTreeNode[] {
	const members: ChapterTreeNode[] = [];

	function visit(current: ChapterTreeNode) {
		if (current.excluded) return;
		members.push(current);
		for (const child of current.children ?? []) {
			visit(child);
		}
	}

	visit(node);
	return members;
}

export function buildDocumentGraph(tree: ChapterTreeNode[]): DocumentGraph {
	const nodesById: Record<number, ChapterTreeNode> = {};
	const unitRootById: Record<number, number | null> = {};
	const pageToIncludedNodeId: Record<number, number | null> = {};
	const pageToUnitRootId: Record<number, number | null> = {};

	function visit(nodes: ChapterTreeNode[], activeUnitRootId: number | null) {
		for (const node of nodes) {
			nodesById[node.id] = node;
			const currentUnitRootId = node.excluded ? activeUnitRootId : (activeUnitRootId ?? node.id);
			unitRootById[node.id] = node.excluded ? activeUnitRootId : currentUnitRootId;

			if (!node.excluded) {
				for (let page = node.start_page; page <= node.end_page; page++) {
					pageToIncludedNodeId[page] = node.id;
					pageToUnitRootId[page] = currentUnitRootId;
				}
			}

			visit(node.children ?? [], currentUnitRootId);
		}
	}

	visit(tree, null);
	return {
		nodesById,
		unitRootById,
		pageToIncludedNodeId,
		pageToUnitRootId
	};
}

export function getProcessingUnits(tree: ChapterTreeNode[]): ChapterProcessingUnit[] {
	const units: ChapterProcessingUnit[] = [];

	function visit(nodes: ChapterTreeNode[], hasIncludedAncestor: boolean) {
		for (const node of nodes) {
			const isIncluded = !node.excluded;
			if (isIncluded && !hasIncludedAncestor) {
				const members = collectIncludedMembers(node);
				const excludedPages = getExcludedPages([node]);
				const includedPages =
					node.end_page - node.start_page + 1 - excludedPages.size;
				units.push({
					id: node.id,
					root: node,
					members,
					includedPages
				});
			}
			visit(node.children ?? [], hasIncludedAncestor || isIncluded);
		}
	}

	visit(tree, false);
	return units;
}

export function getProcessingUnitForChapterId(
	tree: ChapterTreeNode[],
	chapterId: number | null
): ChapterProcessingUnit | null {
	if (chapterId == null) return null;
	const units = getProcessingUnits(tree);
	return (
		units.find((unit) => unit.members.some((member) => member.id === chapterId)) ?? null
	);
}

function getAutoPreviewMode(tree: ChapterTreeNode[], chapterId: number | null): PreviewMode {
	if (chapterId == null) return 'merged';
	const unit = getProcessingUnitForChapterId(tree, chapterId);
	if (!unit) return 'merged';
	return unit.root.id === chapterId ? 'merged' : 'isolated';
}

function getStablePreviewState(
	tree: ChapterTreeNode[],
	activeChapterId: number | null,
	previewMode: PreviewMode
): { activeChapterId: number | null; previewMode: PreviewMode } {
	const activeNode = findChapterById(tree, activeChapterId);
	if (activeNode && !activeNode.excluded) {
		return { activeChapterId: activeNode.id, previewMode };
	}

	const stableActiveChapterId = getStableActiveChapterId(tree, activeChapterId);
	return {
		activeChapterId: stableActiveChapterId,
		previewMode: getAutoPreviewMode(tree, stableActiveChapterId)
	};
}

function getStableReadingChapterId(
	tree: ChapterTreeNode[],
	readingChapterId: number | null,
	fallbackChapterId: number | null
): number | null {
	const readingNode = findChapterById(tree, readingChapterId);
	if (readingNode && !readingNode.excluded) return readingNode.id;
	return fallbackChapterId;
}

export function getPreviewScopeForChapterId(
	tree: ChapterTreeNode[],
	chapterId: number | null,
	mode: PreviewMode
): DocumentPreviewScope | null {
	const fallbackUnit = getProcessingUnits(tree)[0] ?? null;
	if (!fallbackUnit) return null;

	const focusNode = findChapterById(tree, chapterId);
	const stableFocusNode = focusNode && !focusNode.excluded ? focusNode : fallbackUnit.root;
	const unit = getProcessingUnitForChapterId(tree, stableFocusNode.id) ?? fallbackUnit;
	const scopeNode = mode === 'merged' ? unit.root : stableFocusNode;
	const excludedPages = getExcludedPages([scopeNode]);
	const pageNumbers: number[] = [];
	for (let page = scopeNode.start_page; page <= scopeNode.end_page; page++) {
		if (!excludedPages.has(page)) pageNumbers.push(page);
	}

	return {
		key: `${mode}:${scopeNode.id}`,
		mode,
		scopeNode,
		unit,
		focusNode: stableFocusNode,
		targetPage: pageNumbers.find((page) => page >= stableFocusNode.start_page) ?? pageNumbers[0] ?? null,
		pageNumbers,
		sections: collectIncludedMembers(scopeNode),
		includedPages: pageNumbers.length
	};
}

export function getPreviewTargetForChapterId(
	tree: ChapterTreeNode[],
	chapterId: number | null
): ChapterPreviewTarget | null {
	const units = getProcessingUnits(tree);
	const fallbackUnit = units[0] ?? null;
	if (chapterId == null) {
		return fallbackUnit ? { unit: fallbackUnit, focusNode: fallbackUnit.root } : null;
	}

	const focusNode = findChapterById(tree, chapterId);
	if (!focusNode || focusNode.excluded) {
		return fallbackUnit ? { unit: fallbackUnit, focusNode: fallbackUnit.root } : null;
	}

	const unit = getProcessingUnitForChapterId(tree, chapterId);
	return unit ? { unit, focusNode } : null;
}

function getStableActiveChapterId(
	tree: ChapterTreeNode[],
	activeChapterId: number | null
): number | null {
	const activeNode = findChapterById(tree, activeChapterId);
	if (activeNode && !activeNode.excluded) return activeNode.id;
	return getProcessingUnits(tree)[0]?.root.id ?? null;
}

// ── Store factory ─────────────────────────────────────────────────────────────

function createWorkspaceStore() {
	const blank: WorkspaceState = {
		book: null,
		tree: [],
		stats: null,
		cuts: [],
		activeChapterId: null,
		readingChapterId: null,
		previewMode: 'merged',
		previewMemory: {},
		pipelineStep: 'detect',
		exportConfig: { hierarchyMode: 'by_chapter', deckName: '', chapterIds: [] },
		loading: false,
		error: ''
	};

	const { subscribe, set, update } = writable<WorkspaceState>(blank);

	return {
		subscribe,

		/** Initialise the workspace with data loaded by the SvelteKit page loader. Idempotent per book.
		 *  Once a book is initialized the layout data is NOT re-applied to avoid overwriting
		 *  state that was already refreshed from the API (e.g. after modal exclusion operations).
		 *  Use `forceInit` or `refresh` to explicitly update state.
		 */
		init(
			book: BookDetail,
			tree: ChapterTreeNode[],
			stats: ChapterStats | null,
			cuts: Cut[]
		) {
			// Skip re-init if already loaded for this specific book — the `refresh()` method keeps
			// the store up-to-date and we don't want stale layout-load data to overwrite it.
			let current: WorkspaceState | undefined;
			const unsub = subscribe((s) => (current = s));
			unsub();
			if (current?.book?.id === book.id) return;

			// Sync universal cutStore with the loaded cuts.
			cutStore.initFromData(book.id, cuts);

			const splitIds = getProcessingUnits(tree)
				.filter((unit) => unit.root.status === 'split')
				.map((unit) => unit.root.id);
			const pipelineStep = detectInitialStep(tree, cuts);
			const previewState = getStablePreviewState(tree, null, 'merged');
			set({
				book,
				tree,
				stats,
				cuts,
				activeChapterId: previewState.activeChapterId,
				readingChapterId: previewState.activeChapterId,
				previewMode: previewState.previewMode,
				previewMemory: {},
				pipelineStep,
				exportConfig: {
					hierarchyMode: 'by_chapter',
					deckName: book.title,
					chapterIds: splitIds
				},
				loading: false,
				error: ''
			});
		},

		/** Re-fetch tree, stats, and cuts from the API and update state. */
		async refresh(bookId: number) {
			update((s) => ({ ...s, loading: true, error: '' }));
			try {
				const [tree, stats, cuts] = await Promise.all([
					apiClient.getChapterTree(bookId),
					apiClient.getChapterStats(bookId).catch(() => null),
					apiClient.listCuts(bookId)
				]);
				// Sync universal cutStore.
				cutStore.initFromData(bookId, cuts);

				update((s) => {
					const splitIds = getProcessingUnits(tree)
						.filter((unit) => unit.root.status === 'split')
						.map((unit) => unit.root.id);
					const previewState = getStablePreviewState(
						tree,
						s.activeChapterId,
						s.previewMode
					);
					return {
						...s,
						tree,
						stats,
						cuts,
						loading: false,
						activeChapterId: previewState.activeChapterId,
						readingChapterId: getStableReadingChapterId(
							tree,
							s.readingChapterId,
							previewState.activeChapterId
						),
						previewMode: previewState.previewMode,
						exportConfig: { ...s.exportConfig, chapterIds: splitIds }
					};
				});
			} catch (e: unknown) {
				update((s) => ({
					...s,
					loading: false,
					error: e instanceof Error ? e.message : 'Refresh failed'
				}));
			}
		},

		/** Navigate to a pipeline step. */
		setStep(step: PipelineStep) {
			update((s) => ({ ...s, pipelineStep: step }));
		},

		/** Partial update to export config. */
		setExportConfig(config: Partial<ExportConfig>) {
			update((s) => ({ ...s, exportConfig: { ...s.exportConfig, ...config } }));
		},

		setError(error: string) {
			update((s) => ({ ...s, error }));
		},

		clearError() {
			update((s) => ({ ...s, error: '' }));
		},

		setLoading(loading: boolean) {
			update((s) => ({ ...s, loading }));
		},

		/** Set the active (focused) chapter visible across all sub-views. */
		setActiveChapter(id: number | null, mode: PreviewMode | 'auto' = 'auto') {
			update((s) => {
				const activeChapterId = getStableActiveChapterId(s.tree, id);
				return {
					...s,
					activeChapterId,
					readingChapterId: activeChapterId,
					previewMode:
						mode === 'auto'
							? getAutoPreviewMode(s.tree, activeChapterId)
							: mode
				};
			});
		},

		setPreviewMode(mode: PreviewMode) {
			update((s) => ({
				...s,
				previewMode: mode
			}));
		},

		setReadingChapter(id: number | null) {
			update((s) => ({
				...s,
				readingChapterId: id
			}));
		},

		rememberPreviewPosition(
			scopeKey: string,
			scrollTop: number,
			pageNumber: number | null
		) {
			update((s) => ({
				...s,
				previewMemory: {
					...s.previewMemory,
					[scopeKey]: { scrollTop, pageNumber }
				}
			}));
		},

		/** Force re-init (e.g. when navigating to a different book). */
		forceInit(
			book: BookDetail,
			tree: ChapterTreeNode[],
			stats: ChapterStats | null,
			cuts: Cut[]
		) {
			// Sync universal cutStore.
			cutStore.initFromData(book.id, cuts);

			const splitIds = getProcessingUnits(tree)
				.filter((unit) => unit.root.status === 'split')
				.map((unit) => unit.root.id);
			const pipelineStep = detectInitialStep(tree, cuts);
			const previewState = getStablePreviewState(tree, null, 'merged');
			set({
				book,
				tree,
				stats,
				cuts,
				activeChapterId: previewState.activeChapterId,
				readingChapterId: previewState.activeChapterId,
				previewMode: previewState.previewMode,
				previewMemory: {},
				pipelineStep,
				exportConfig: {
					hierarchyMode: 'by_chapter',
					deckName: book.title,
					chapterIds: splitIds
				},
				loading: false,
				error: ''
			});
		},

		/** Update a single cut's fields in local state (optimistic). */
		updateCutLocally(cutId: number, updates: Partial<Cut>) {
			let newCuts: Cut[] = [];
			update((s) => {
				newCuts = s.cuts.map((c) => (c.id === cutId ? { ...c, ...updates } : c));
				return { ...s, cuts: newCuts };
			});
			cutStore.setCuts(newCuts);
		},

		/** Remove a single cut from local state (optimistic). */
		removeCutLocally(cutId: number) {
			let newCuts: Cut[] = [];
			update((s) => {
				newCuts = s.cuts.filter((c) => c.id !== cutId);
				return { ...s, cuts: newCuts };
			});
			cutStore.setCuts(newCuts);
		},

		/** Keep only the selected chapter subtrees included. */
		async includeOnly(chapterIds: number[]) {
			let bookId: number | undefined;
			let previousTree: ChapterTreeNode[] = [];
			let previousActiveChapterId: number | null = null;
			let previousReadingChapterId: number | null = null;
			let previousPreviewMode: PreviewMode = 'merged';
			const unsub = subscribe((s) => {
				bookId = s.book?.id;
				previousTree = s.tree;
				previousActiveChapterId = s.activeChapterId;
				previousReadingChapterId = s.readingChapterId;
				previousPreviewMode = s.previewMode;
			});
			unsub();
			if (!bookId) return;

			update((s) => {
				const tree = setIncludedOnlyInTree(s.tree, new Set(chapterIds));
				const previewState = getStablePreviewState(tree, s.activeChapterId, s.previewMode);
				return {
					...s,
					tree,
					activeChapterId: previewState.activeChapterId,
					readingChapterId: getStableReadingChapterId(
						tree,
						s.readingChapterId,
						previewState.activeChapterId
					),
					previewMode: previewState.previewMode
				};
			});

			try {
				await apiClient.includeOnlyChapters(bookId, chapterIds);
				await this.refresh(bookId);
			} catch (e: unknown) {
				const previewState = getStablePreviewState(
					previousTree,
					previousActiveChapterId,
					previousPreviewMode
				);
				update((s) => ({
					...s,
					tree: previousTree,
					activeChapterId: previewState.activeChapterId,
					readingChapterId: getStableReadingChapterId(
						previousTree,
						previousReadingChapterId,
						previewState.activeChapterId
					),
					previewMode: previewState.previewMode,
					error: e instanceof Error ? e.message : 'Failed to replace inclusion'
				}));
			}
		},

		/** Toggle excluded state on a chapter (cascades to descendants via backend).
		 *  Optimistically updates the local tree immediately, then reconciles with the server. */
		async toggleExclude(chapterId: number) {
			let bookId: number | undefined;
			let currentExcluded = false;
			let previousActiveChapterId: number | null = null;
			let previousReadingChapterId: number | null = null;
			let previousPreviewMode: PreviewMode = 'merged';
			const unsub = subscribe((s) => {
				bookId = s.book?.id;
				const node = flatTree(s.tree).find((n) => n.id === chapterId);
				if (node) currentExcluded = node.excluded;
				previousActiveChapterId = s.activeChapterId;
				previousReadingChapterId = s.readingChapterId;
				previousPreviewMode = s.previewMode;
			});
			unsub();
			if (!bookId) return;

			// Optimistic: toggle immediately in local state
			const newExcluded = !currentExcluded;
			update((s) => {
				const tree = setExcludedInTree(
					s.tree,
					new Set([chapterId]),
					newExcluded,
					newExcluded ? 'manual' : undefined
				);
				const previewState = getStablePreviewState(tree, s.activeChapterId, s.previewMode);
				return {
					...s,
					tree,
					activeChapterId: previewState.activeChapterId,
					readingChapterId: getStableReadingChapterId(
						tree,
						s.readingChapterId,
						previewState.activeChapterId
					),
					previewMode: previewState.previewMode
				};
			});

			try {
				await apiClient.toggleChapterExclude(chapterId);
				// Reconcile with server to pick up any cascaded state
				await this.refresh(bookId);
			} catch (e: unknown) {
				// Revert optimistic update on failure
				update((s) => {
					const tree = setExcludedInTree(
						s.tree,
						new Set([chapterId]),
						currentExcluded,
						currentExcluded ? 'manual' : undefined
					);
					const previewState = getStablePreviewState(
						tree,
						previousActiveChapterId,
						previousPreviewMode
					);
					return {
						...s,
						tree,
						activeChapterId: previewState.activeChapterId,
						readingChapterId: getStableReadingChapterId(
							tree,
							previousReadingChapterId,
							previewState.activeChapterId
						),
						previewMode: previewState.previewMode,
						error: e instanceof Error ? e.message : 'Failed to toggle exclusion'
					};
				});
			}
		},

		/** Batch exclude/include chapters (cascades to descendants via backend).
		 *  Optimistically updates the local tree immediately, then reconciles with the server. */
		async batchExclude(chapterIds: number[], excluded: boolean, exclusionReason?: string) {
			let bookId: number | undefined;
			let previousTree: ChapterTreeNode[] = [];
			let previousActiveChapterId: number | null = null;
			let previousReadingChapterId: number | null = null;
			let previousPreviewMode: PreviewMode = 'merged';
			const unsub = subscribe((s) => {
				bookId = s.book?.id;
				previousTree = s.tree;
				previousActiveChapterId = s.activeChapterId;
				previousReadingChapterId = s.readingChapterId;
				previousPreviewMode = s.previewMode;
			});
			unsub();
			if (!bookId) return;

			// Optimistic: update immediately in local state
			const targetIds = new Set(chapterIds);
			update((s) => {
				const tree = setExcludedInTree(s.tree, targetIds, excluded, exclusionReason);
				const previewState = getStablePreviewState(tree, s.activeChapterId, s.previewMode);
				return {
					...s,
					tree,
					activeChapterId: previewState.activeChapterId,
					readingChapterId: getStableReadingChapterId(
						tree,
						s.readingChapterId,
						previewState.activeChapterId
					),
					previewMode: previewState.previewMode
				};
			});

			try {
				await apiClient.batchExcludeChapters(chapterIds, excluded, exclusionReason);
				// Reconcile with server
				await this.refresh(bookId);
			} catch (e: unknown) {
				// Revert optimistic update on failure
				const previewState = getStablePreviewState(
					previousTree,
					previousActiveChapterId,
					previousPreviewMode
				);
				update((s) => ({
					...s,
					tree: previousTree,
					activeChapterId: previewState.activeChapterId,
					readingChapterId: getStableReadingChapterId(
						previousTree,
						previousReadingChapterId,
						previewState.activeChapterId
					),
					previewMode: previewState.previewMode,
					error: e instanceof Error ? e.message : 'Failed to batch update exclusions'
				}));
			}
		},

		/** Delete cuts on specified pages (used for cleanup after exclusion).
		 *  Optimistically removes locally, then deletes in parallel on the server.
		 *  Reverts local removal if any server delete fails. */
		async deleteCutsOnPages(pages: Set<number>) {
			let cutsToDelete: Cut[] = [];
			const unsub = subscribe((s) => {
				cutsToDelete = s.cuts.filter((c) => pages.has(c.page_number));
			});
			unsub();
			if (cutsToDelete.length === 0) return;

			// Optimistic: bulk-remove cuts locally in one update (avoids N individual setCuts calls)
			const deleteIds = new Set(cutsToDelete.map((c) => c.id));
			let newCuts: Cut[] = [];
			update((s) => {
				newCuts = s.cuts.filter((c) => !deleteIds.has(c.id));
				return { ...s, cuts: newCuts };
			});
			cutStore.setCuts(newCuts);

			try {
				await Promise.all(cutsToDelete.map((cut) => apiClient.deleteCut(cut.id)));
			} catch (e: unknown) {
				// Revert: restore the optimistically removed cuts
				let revertedCuts: Cut[] = [];
				update((s) => {
					revertedCuts = [...s.cuts, ...cutsToDelete];
					return {
						...s,
						cuts: revertedCuts,
						error: e instanceof Error ? e.message : 'Failed to delete cuts on excluded pages'
					};
				});
				cutStore.setCuts(revertedCuts);
			}
		}
	};
}

/** Get page ranges covered by excluded chapters. */
export function getExcludedPageRanges(tree: ChapterTreeNode[]): [number, number][] {
	const ranges: [number, number][] = [];
	for (const node of flatTree(tree)) {
		if (node.excluded) {
			ranges.push([node.start_page, node.end_page]);
		}
	}
	return ranges;
}

/** Build a Set of excluded page numbers for fast lookup. */
export function getExcludedPages(tree: ChapterTreeNode[]): Set<number> {
	const pageState = new Map<number, boolean>();

	function paint(nodes: ChapterTreeNode[]) {
		for (const node of nodes) {
			for (let page = node.start_page; page <= node.end_page; page++) {
				pageState.set(page, node.excluded);
			}
			paint(node.children ?? []);
		}
	}

	paint(tree);
	return new Set(
		[...pageState.entries()]
			.filter(([, excluded]) => excluded)
			.map(([page]) => page)
	);
}

/** Estimate the number of Anki cards from cuts (front/back pairing), excluding cuts on excluded pages. */
export function estimateCardCount(cuts: Cut[], excludedPages?: Set<number>): number {
	const sorted = [...cuts]
		.filter((c) => c.section_type !== 'exclude')
		.filter((c) => !excludedPages || !excludedPages.has(c.page_number))
		.sort(
			(a, b) =>
				(a.absolute_y != null && b.absolute_y != null
					? a.absolute_y - b.absolute_y
					: (a.absolute_y != null ? -1 : b.absolute_y != null ? 1 : 0)) ||
				a.page_number - b.page_number ||
				a.section_order - b.section_order ||
				a.id - b.id
		);
	let count = 0;
	let i = 0;
	while (i < sorted.length) {
		if (sorted[i].section_type === 'front') {
			count++;
			while (i < sorted.length && sorted[i].section_type === 'front') i++;
			while (i < sorted.length && sorted[i].section_type === 'back') i++;
		} else {
			i++;
		}
	}
	return count;
}

export const workspace = createWorkspaceStore();

// ── Shared actions ────────────────────────────────────────────────────────────
// Business-logic helpers that multiple routes previously duplicated inline.

/** Download an .apkg deck for a single chapter. Used by pipeline export and anki-builder. */
export async function downloadChapterDeck(
	bookId: number,
	chapterId: number,
	chapterTitle: string,
	cuts: Cut[]
): Promise<void> {
	const chapter = flatTree(workspace_snapshot().tree).find((ch) => ch.id === chapterId);
	if (!chapter) return;
	const chapterCutIds = cuts
		.filter(
			(c) =>
				c.page_number >= chapter.start_page &&
				c.page_number <= chapter.end_page &&
				c.section_type !== 'exclude'
		)
		.map((c) => c.id);
	if (chapterCutIds.length === 0) {
		toast.warning('No cuts found for this chapter');
		return;
	}
	try {
		const result = await apiClient.generateDeck(bookId, chapterTitle, chapterCutIds);
		const url = triggerBlobDownload(result.blob, result.filename);
		URL.revokeObjectURL(url);
	} catch {
		toast.error('Failed to download chapter deck');
	}
}

/** Download a combined mega-deck .apkg for the book. Used by pipeline export and anki-builder. */
export async function downloadMegaDeck(
	bookId: number,
	hierarchyMode: 'flat' | 'by_chapter' | 'by_section',
	chapterIds: number[],
	deckName?: string
): Promise<boolean> {
	if (chapterIds.length === 0) return false;
	try {
		const result = await apiClient.generateMegaDeck(bookId, hierarchyMode, chapterIds, deckName);
		const url = triggerBlobDownload(result.blob, result.filename);
		URL.revokeObjectURL(url);
		return true;
	} catch {
		return false;
	}
}

/** Synchronous snapshot of current workspace state. */
function workspace_snapshot(): WorkspaceState {
	let current: WorkspaceState | undefined;
	const unsub = workspace.subscribe((s) => (current = s));
	unsub();
	return current!;
}

// ── Derived global state ──────────────────────────────────────────────────────
// Reactive projections of the workspace store. All UI components should read
// from these instead of recomputing locally. Each derived store auto-updates
// whenever the workspace changes.

/** Flat list of all chapters (tree flattened depth-first). */
export const chapterList = derived(workspace, ($ws) => flatTree($ws.tree));

/** Per-chapter inclusion metadata for O(1) lookup. */
export const inclusionMap = derived(workspace, ($ws) => {
	const map: Record<number, ChapterInclusion> = {};
	for (const ch of flatTree($ws.tree)) {
		map[ch.id] = {
			included: !ch.excluded,
			excluded: ch.excluded,
			split: ch.status === 'split',
			level: ch.level,
			reason: ch.exclusion_reason
		};
	}
	return map;
});

/** Cuts grouped by chapter (keyed by chapter ID).
 *  A cut belongs to a chapter if its page_number falls within [start_page, end_page].
 *  Cuts remain local to each chapter for independent editing and export. */
export const chapterCutsMap = derived(workspace, ($ws) => {
	const flat = flatTree($ws.tree);
	const map: Record<number, Cut[]> = {};
	for (const ch of flat) {
		map[ch.id] = [];
	}
	// Assign each cut to the most specific (deepest/smallest-range) chapter
	for (const cut of $ws.cuts) {
		let bestMatch: ChapterTreeNode | null = null;
		for (const ch of flat) {
			if (cut.page_number >= ch.start_page && cut.page_number <= ch.end_page) {
				if (!bestMatch || (ch.end_page - ch.start_page) < (bestMatch.end_page - bestMatch.start_page)) {
					bestMatch = ch;
				}
			}
		}
		if (bestMatch) {
			map[bestMatch.id].push(cut);
		}
	}
	return map;
});

/** Set of page numbers covered by excluded chapters. */
export const excludedPageSet = derived(workspace, ($ws) => getExcludedPages($ws.tree));

/** Estimated total Anki card count (excluding cards on excluded pages). */
export const totalCardCount = derived(workspace, ($ws) =>
	estimateCardCount($ws.cuts, getExcludedPages($ws.tree))
);

/** Chapters that have been split into individual PDFs. */
export const splitChapterList = derived(workspace, ($ws) =>
	flatTree($ws.tree).filter((n) => n.status === 'split')
);

/** Chapters not excluded (included in card generation/export). */
export const includedChapterList = derived(workspace, ($ws) =>
	flatTree($ws.tree).filter((n) => !n.excluded)
);

/** Top-level included units that actually enter the pipeline. */
export const processingUnitList = derived(workspace, ($ws) => getProcessingUnits($ws.tree));

/** Processing units that already have extracted PDFs. */
export const splitProcessingUnitList = derived(workspace, ($ws) =>
	getProcessingUnits($ws.tree).filter((unit) => unit.root.status === 'split')
);

/** Indexed document graph for fast page and hierarchy lookups. */
export const documentGraph = derived(workspace, ($ws) => buildDocumentGraph($ws.tree));

/** Active preview scope drives the document engine (merged chapter or isolated section). */
export const activePreviewScope = derived(workspace, ($ws) =>
	getPreviewScopeForChapterId($ws.tree, $ws.activeChapterId, $ws.previewMode)
);

/** Sidebar and tree highlight follow the current reading position when available. */
export const previewHighlightedChapterId = derived(workspace, ($ws) => {
	const readingNode = findChapterById($ws.tree, $ws.readingChapterId);
	if (readingNode && !readingNode.excluded) return readingNode.id;
	return $ws.activeChapterId;
});

/** Legacy-compatible preview target view. */
export const activePreviewTarget = derived(activePreviewScope, ($scope) =>
	$scope
		? {
				unit: $scope.unit,
				focusNode: $scope.focusNode
			}
		: null
);

/** Convenience access to the active processing unit root. */
export const activeProcessingUnit = derived(activePreviewScope, ($scope) => $scope?.unit ?? null);
