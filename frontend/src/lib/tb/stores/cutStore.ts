/**
 * Universal Cut Store — single source of truth for all cuts across the application.
 *
 * Replaces:
 * - `workspace.cuts` in bookWorkspace.ts (removed — workspace derived stores now read `allCuts` here)
 * - Local `cuts` arrays in pdf-cutter/[id] and auto-cutter/[id]
 * - The deprecated `cuts.ts` store
 *
 * Features:
 * - Hydrates from backend on book load
 * - Optimistic updates with rollback on failure
 * - Debounced batch saves to avoid API flood
 * - Version tracking for conflict detection
 * - Undo/redo stack for editor operations
 */
import { writable, derived, get } from 'svelte/store';
import type { Cut, CutBatchUpdateItem, ProposedCut } from '$lib/api/types';
import { apiClient } from '$lib/api/client';

// ── Types ─────────────────────────────────────────────────────────────────────

export type OriginModule = 'manual' | 'auto-cutter' | 'cv-advanced' | 'ankify' | 'pdf-cutter' | 'manual-cutter';

export interface CutStoreState {
	/** Currently loaded book ID. Null when no book is active. */
	bookId: number | null;
	/** All cuts for the active book. */
	cuts: Cut[];
	/** Cuts currently being saved to backend (pending optimistic updates). */
	pendingIds: Set<number>;
	/** IDs of cuts that failed to save. */
	failedIds: Set<number>;
	/** Whether the store is currently loading from backend. */
	loading: boolean;
	/** Last error message. */
	error: string;
	/**
	 * Transient "proposed layer": cuts produced by a tool run (auto-detect, cv-cards, …)
	 * that the user can review and Accept/Reject. NOT persisted and NOT part of the
	 * undo stack — only Accept (which commits them as real cuts) is undoable.
	 */
	proposed: ProposedCut[];
	/** Which tool/module produced the current proposed overlay. */
	proposedOrigin: OriginModule | null;
}

export interface UndoableAction {
	type: 'create' | 'update' | 'delete' | 'batch';
	/** Snapshot of affected cuts BEFORE the action (for undo). */
	before: Cut[];
	/** Snapshot of affected cuts AFTER the action (for redo). */
	after: Cut[];
	/** Timestamp for ordering. */
	timestamp: number;
}

/**
 * Map a transient ProposedCut (from a tool run) into a creatable Cut input.
 * Tool-specific signals (suitability, heading path, keywords, span) are preserved
 * in `extra_metadata` so nothing is lost when the proposed cut is committed.
 */
function proposedToCutInput(
	p: ProposedCut,
	bookId: number
): Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'> {
	return {
		book_id: bookId,
		page_number: p.page_number,
		x: p.x,
		y: p.y,
		width: p.width,
		height: p.height,
		absolute_y: p.absolute_y,
		absolute_height: p.absolute_height,
		section_type: p.section_type,
		section_order: p.section_order,
		card_type: 'basic',
		front_text: p.front_text,
		back_text: p.back_text,
		tags: p.heading_path || undefined,
		extra_metadata: {
			suitability_score: p.suitability_score,
			suitability_label: p.suitability_label,
			heading_path: p.heading_path,
			card_index: p.card_index,
			content_type: p.content_type,
			keywords: p.keywords,
			...(p.semantic_type ? { semantic_type: p.semantic_type } : {}),
			...(p.end_page != null ? { end_page: p.end_page, end_y: p.end_y } : {})
		}
	};
}

// ── Store factory ─────────────────────────────────────────────────────────────

function createCutStore() {
	const blank: CutStoreState = {
		bookId: null,
		cuts: [],
		pendingIds: new Set(),
		failedIds: new Set(),
		loading: false,
		error: '',
		proposed: [],
		proposedOrigin: null,
	};

	const { subscribe, set, update } = writable<CutStoreState>(blank);

	// ── Undo/redo stacks ──────────────────────────────────────────────────
	let undoStack: UndoableAction[] = [];
	let redoStack: UndoableAction[] = [];
	const MAX_UNDO = 50;

	// ── Debounced save queue ──────────────────────────────────────────────
	let saveQueue: Map<number, Partial<Cut>> = new Map();
	let saveTimer: ReturnType<typeof setTimeout> | null = null;
	const SAVE_DEBOUNCE_MS = 800;

	function pushUndo(action: UndoableAction) {
		undoStack.push(action);
		if (undoStack.length > MAX_UNDO) undoStack.shift();
		redoStack = []; // new action invalidates redo
	}

	function snapshot(): CutStoreState {
		return get({ subscribe });
	}

	async function flushSaveQueue() {
		if (saveQueue.size === 0) return;

		const state = snapshot();
		const items: CutBatchUpdateItem[] = [];

		for (const [cutId, updates] of saveQueue) {
			const cut = state.cuts.find(c => c.id === cutId);
			items.push({
				id: cutId,
				updates,
				expected_version: cut?.version,
			});
		}

		const queuedIds = new Set(saveQueue.keys());
		saveQueue = new Map();

		update(s => ({
			...s,
			pendingIds: new Set([...s.pendingIds, ...queuedIds]),
		}));

		try {
			const updated = await apiClient.updateCutsBatch(items);
			update(s => {
				const cutsMap = new Map(s.cuts.map(c => [c.id, c]));
				for (const u of updated) {
					cutsMap.set(u.id, u);
				}
				return {
					...s,
					cuts: Array.from(cutsMap.values()),
					pendingIds: new Set([...s.pendingIds].filter(id => !queuedIds.has(id))),
					failedIds: new Set([...s.failedIds].filter(id => !queuedIds.has(id))),
				};
			});
		} catch (e) {
			update(s => ({
				...s,
				pendingIds: new Set([...s.pendingIds].filter(id => !queuedIds.has(id))),
				failedIds: new Set([...s.failedIds, ...queuedIds]),
				error: e instanceof Error ? e.message : 'Failed to save cuts',
			}));
		}
	}

	function scheduleSave(cutId: number, updates: Partial<Cut>) {
		const existing = saveQueue.get(cutId) ?? {};
		saveQueue.set(cutId, { ...existing, ...updates });

		if (saveTimer) clearTimeout(saveTimer);
		saveTimer = setTimeout(() => {
			saveTimer = null;
			flushSaveQueue();
		}, SAVE_DEBOUNCE_MS);
	}

	const api = {
		subscribe,

		// ── Lifecycle ─────────────────────────────────────────────────────

		/** Load all cuts for a book from backend. */
		async hydrate(bookId: number) {
			update(s => ({ ...s, bookId, loading: true, error: '' }));
			try {
				const cuts = await apiClient.listCuts(bookId);
				set({
					bookId,
					cuts,
					pendingIds: new Set(),
					failedIds: new Set(),
					loading: false,
					error: '',
					proposed: [],
					proposedOrigin: null,
				});
				undoStack = [];
				redoStack = [];
			} catch (e) {
				update(s => ({
					...s,
					loading: false,
					error: e instanceof Error ? e.message : 'Failed to load cuts',
				}));
			}
		},

		/** Directly set cuts (e.g., from page data loader without extra API call). */
		initFromData(bookId: number, cuts: Cut[]) {
			set({
				bookId,
				cuts,
				pendingIds: new Set(),
				failedIds: new Set(),
				loading: false,
				error: '',
				proposed: [],
				proposedOrigin: null,
			});
			undoStack = [];
			redoStack = [];
		},

		/** Clear all state (on navigation away). */
		reset() {
			if (saveTimer) {
				clearTimeout(saveTimer);
				saveTimer = null;
			}
			// Flush any pending saves before reset
			flushSaveQueue();
			set(blank);
			undoStack = [];
			redoStack = [];
		},

		// ── CRUD Operations (optimistic + backend sync) ───────────────────

		/** Create a new cut. Optimistic with rollback. */
		async createCut(
			cut: Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'>,
			origin?: OriginModule
		): Promise<Cut | null> {
			const tempId = -(Date.now() + Math.random());
			const tempCut: Cut = {
				...cut,
				id: tempId,
				origin_module: origin ?? cut.origin_module,
				version: 0,
				created_at: new Date().toISOString(),
			};

			// Optimistic add
			update(s => ({ ...s, cuts: [...s.cuts, tempCut] }));

			try {
				const created = await apiClient.createCut({
					...cut,
					origin_module: origin ?? cut.origin_module,
				});

				update(s => ({
					...s,
					cuts: s.cuts.map(c => c.id === tempId ? created : c),
				}));

				pushUndo({
					type: 'create',
					before: [],
					after: [created],
					timestamp: Date.now(),
				});

				return created;
			} catch (e) {
				// Rollback
				update(s => ({
					...s,
					cuts: s.cuts.filter(c => c.id !== tempId),
					error: e instanceof Error ? e.message : 'Failed to create cut',
				}));
				return null;
			}
		},

		/** Create multiple cuts at once. Optimistic with rollback. */
		async createCutsBatch(
			cuts: Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'>[],
			origin?: OriginModule
		): Promise<Cut[]> {
			const tempCuts: Cut[] = cuts.map((cut, i) => ({
				...cut,
				id: -(Date.now() + i),
				origin_module: origin ?? cut.origin_module,
				version: 0,
				created_at: new Date().toISOString(),
			}));
			const tempIds = new Set(tempCuts.map(c => c.id));

			update(s => ({ ...s, cuts: [...s.cuts, ...tempCuts] }));

			try {
				const created = await apiClient.createCutsBatch(
					cuts.map(c => ({ ...c, origin_module: origin ?? c.origin_module }))
				);

				update(s => ({
					...s,
					cuts: [...s.cuts.filter(c => !tempIds.has(c.id)), ...created],
				}));

				pushUndo({
					type: 'batch',
					before: [],
					after: created,
					timestamp: Date.now(),
				});

				return created;
			} catch (e) {
				update(s => ({
					...s,
					cuts: s.cuts.filter(c => !tempIds.has(c.id)),
					error: e instanceof Error ? e.message : 'Failed to create cuts',
				}));
				return [];
			}
		},

		/** Update a cut. Applies optimistically and debounces backend save. */
		updateCut(cutId: number, updates: Partial<Cut>) {
			const state = snapshot();
			const before = state.cuts.find(c => c.id === cutId);
			if (!before) return;

			pushUndo({
				type: 'update',
				before: [before],
				after: [{ ...before, ...updates }],
				timestamp: Date.now(),
			});

			update(s => ({
				...s,
				cuts: s.cuts.map(c => c.id === cutId ? { ...c, ...updates } : c),
			}));

			scheduleSave(cutId, updates);
		},

		/** Delete a cut. Optimistic with rollback. */
		async deleteCut(cutId: number): Promise<boolean> {
			const state = snapshot();
			const cut = state.cuts.find(c => c.id === cutId);
			if (!cut) return false;

			update(s => ({
				...s,
				cuts: s.cuts.filter(c => c.id !== cutId),
			}));

			try {
				await apiClient.deleteCut(cutId);
				pushUndo({
					type: 'delete',
					before: [cut],
					after: [],
					timestamp: Date.now(),
				});
				return true;
			} catch (e) {
				update(s => ({
					...s,
					cuts: [...s.cuts, cut],
					error: e instanceof Error ? e.message : 'Failed to delete cut',
				}));
				return false;
			}
		},

		/** Delete all cuts for the loaded book. */
		async deleteAllCuts(): Promise<boolean> {
			const state = snapshot();
			if (!state.bookId) return false;
			const allCuts = [...state.cuts];

			update(s => ({ ...s, cuts: [] }));

			try {
				await apiClient.deleteAllCuts(state.bookId);
				pushUndo({
					type: 'batch',
					before: allCuts,
					after: [],
					timestamp: Date.now(),
				});
				return true;
			} catch (e) {
				update(s => ({
					...s,
					cuts: allCuts,
					error: e instanceof Error ? e.message : 'Failed to delete all cuts',
				}));
				return false;
			}
		},

		/** Delete cuts on specific pages (e.g., after chapter exclusion). */
		async deleteCutsOnPages(pages: Set<number>): Promise<void> {
			const state = snapshot();
			const cutsToDelete = state.cuts.filter(c => pages.has(c.page_number));
			if (cutsToDelete.length === 0) return;

			update(s => ({
				...s,
				cuts: s.cuts.filter(c => !pages.has(c.page_number)),
			}));

			try {
				await Promise.all(cutsToDelete.map(c => apiClient.deleteCut(c.id)));
			} catch {
				update(s => ({
					...s,
					cuts: [...s.cuts, ...cutsToDelete],
					error: 'Failed to delete cuts on excluded pages',
				}));
			}
		},

		/** Force flush pending debounced saves immediately. */
		async flush(): Promise<void> {
			if (saveTimer) {
				clearTimeout(saveTimer);
				saveTimer = null;
			}
			await flushSaveQueue();
		},

		// ── Undo / Redo ───────────────────────────────────────────────────

		get canUndo() {
			return undoStack.length > 0;
		},

		get canRedo() {
			return redoStack.length > 0;
		},

		async undo(): Promise<void> {
			const action = undoStack.pop();
			if (!action) return;

			const state = snapshot();

			if (action.type === 'create') {
				// Undo create = delete the created cuts
				for (const cut of action.after) {
					try { await apiClient.deleteCut(cut.id); } catch { /* best effort */ }
				}
				const afterIds = new Set(action.after.map(c => c.id));
				update(s => ({
					...s,
					cuts: s.cuts.filter(c => !afterIds.has(c.id)),
				}));
			} else if (action.type === 'delete') {
				// Undo delete = recreate the deleted cuts
				try {
					const recreated = await apiClient.createCutsBatch(
						action.before.map(({ id, created_at, updated_at, version, ...rest }) => rest)
					);
					update(s => ({ ...s, cuts: [...s.cuts, ...recreated] }));
				} catch { /* best effort */ }
			} else if (action.type === 'update') {
				// Undo update = restore previous values
				for (const before of action.before) {
					const { id, created_at, updated_at, version, ...fields } = before;
					try { await apiClient.updateCut(id, fields); } catch { /* best effort */ }
				}
				update(s => ({
					...s,
					cuts: s.cuts.map(c => {
						const prev = action.before.find(b => b.id === c.id);
						return prev ?? c;
					}),
				}));
			} else if (action.type === 'batch') {
				if (action.after.length > 0 && action.before.length === 0) {
					// Undo batch create = delete
					for (const cut of action.after) {
						try { await apiClient.deleteCut(cut.id); } catch { /* best effort */ }
					}
					const afterIds = new Set(action.after.map(c => c.id));
					update(s => ({
						...s,
						cuts: s.cuts.filter(c => !afterIds.has(c.id)),
					}));
				} else if (action.before.length > 0 && action.after.length === 0) {
					// Undo batch delete = recreate
					try {
						const recreated = await apiClient.createCutsBatch(
							action.before.map(({ id, created_at, updated_at, version, ...rest }) => rest)
						);
						update(s => ({ ...s, cuts: [...s.cuts, ...recreated] }));
					} catch { /* best effort */ }
				}
			}

			redoStack.push(action);
		},

		async redo(): Promise<void> {
			const action = redoStack.pop();
			if (!action) return;

			if (action.type === 'create') {
				try {
					const recreated = await apiClient.createCutsBatch(
						action.after.map(({ id, created_at, updated_at, version, ...rest }) => rest)
					);
					update(s => ({ ...s, cuts: [...s.cuts, ...recreated] }));
				} catch { /* best effort */ }
			} else if (action.type === 'delete') {
				for (const cut of action.before) {
					try { await apiClient.deleteCut(cut.id); } catch { /* best effort */ }
				}
				const beforeIds = new Set(action.before.map(c => c.id));
				update(s => ({
					...s,
					cuts: s.cuts.filter(c => !beforeIds.has(c.id)),
				}));
			} else if (action.type === 'update') {
				for (const after of action.after) {
					const { id, created_at, updated_at, version, ...fields } = after;
					try { await apiClient.updateCut(id, fields); } catch { /* best effort */ }
				}
				update(s => ({
					...s,
					cuts: s.cuts.map(c => {
						const next = action.after.find(a => a.id === c.id);
						return next ?? c;
					}),
				}));
			} else if (action.type === 'batch') {
				if (action.after.length > 0 && action.before.length === 0) {
					try {
						const recreated = await apiClient.createCutsBatch(
							action.after.map(({ id, created_at, updated_at, version, ...rest }) => rest)
						);
						update(s => ({ ...s, cuts: [...s.cuts, ...recreated] }));
					} catch { /* best effort */ }
				} else if (action.before.length > 0 && action.after.length === 0) {
					for (const cut of action.before) {
						try { await apiClient.deleteCut(cut.id); } catch { /* best effort */ }
					}
					const beforeIds = new Set(action.before.map(c => c.id));
					update(s => ({
						...s,
						cuts: s.cuts.filter(c => !beforeIds.has(c.id)),
					}));
				}
			}

			undoStack.push(action);
		},

		// ── Local-only helpers (no backend call) ──────────────────────────

		/** Used by workspace integrations that batch-refresh from API. */
		setCuts(cuts: Cut[]) {
			update(s => ({ ...s, cuts }));
		},

		setError(error: string) {
			update(s => ({ ...s, error }));
		},

		clearError() {
			update(s => ({ ...s, error: '' }));
		},

		// ── Proposed layer (transient tool-run overlay; NOT persisted, NOT in undo) ──

		/** Replace the proposed-cut overlay produced by a tool run (auto-detect, cv-cards, …). */
		setProposed(cuts: ProposedCut[], origin: OriginModule) {
			update(s => ({ ...s, proposed: cuts, proposedOrigin: origin }));
		},

		/** Discard the proposed overlay without committing. */
		clearProposed() {
			update(s => ({ ...s, proposed: [], proposedOrigin: null }));
		},

		/** Commit ALL proposed cuts as real cuts (one undoable batch), then clear the overlay. */
		async acceptProposed(): Promise<Cut[]> {
			const state = snapshot();
			if (state.proposed.length === 0 || state.bookId == null) return [];
			const origin = state.proposedOrigin ?? undefined;
			const inputs = state.proposed.map((p) => proposedToCutInput(p, state.bookId!));
			const created = await api.createCutsBatch(inputs, origin);
			update(s => ({ ...s, proposed: [], proposedOrigin: null }));
			return created;
		},

		/** Commit only the proposed cuts whose temp_id is in `tempIds`; keep the rest for review. */
		async acceptProposedSubset(tempIds: Set<string>): Promise<Cut[]> {
			const state = snapshot();
			if (state.bookId == null) return [];
			const chosen = state.proposed.filter((p) => tempIds.has(p.temp_id));
			if (chosen.length === 0) return [];
			const origin = state.proposedOrigin ?? undefined;
			const inputs = chosen.map((p) => proposedToCutInput(p, state.bookId!));
			const created = await api.createCutsBatch(inputs, origin);
			update(s => ({ ...s, proposed: s.proposed.filter((p) => !tempIds.has(p.temp_id)) }));
			return created;
		},
	};

	return api;
}

export const cutStore = createCutStore();

// ── Derived Stores ────────────────────────────────────────────────────────────

/** All cuts for the active book (convenience accessor). */
export const allCuts = derived(cutStore, ($s) => $s.cuts);

/** Cuts grouped by page number. */
export const cutsByPage = derived(cutStore, ($s) => {
	const map: Record<number, Cut[]> = {};
	for (const cut of $s.cuts) {
		(map[cut.page_number] ??= []).push(cut);
	}
	return map;
});

/** Cuts grouped by origin module. */
export const cutsByOrigin = derived(cutStore, ($s) => {
	const map: Record<string, Cut[]> = {};
	for (const cut of $s.cuts) {
		const origin = cut.origin_module ?? 'unknown';
		(map[origin] ??= []).push(cut);
	}
	return map;
});

/** IDs of cuts that are pending save. */
export const pendingCutIds = derived(cutStore, ($s) => $s.pendingIds);

/** IDs of cuts that failed to save. */
export const failedCutIds = derived(cutStore, ($s) => $s.failedIds);

/** Whether any saves are in flight. */
export const isSaving = derived(cutStore, ($s) => $s.pendingIds.size > 0);

/** Whether the store has an error. */
export const hasError = derived(cutStore, ($s) => $s.error.length > 0);

/** Transient proposed-cut overlay from the latest tool run (pre-accept review). */
export const proposedCuts = derived(cutStore, ($s) => $s.proposed);

/** Whether a tool run has proposed cuts awaiting accept/reject. */
export const hasProposed = derived(cutStore, ($s) => $s.proposed.length > 0);
