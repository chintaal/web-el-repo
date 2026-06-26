/**
 * Universal Preview Store — centralized state for document viewing across all routes.
 *
 * Manages: scroll position, zoom, pan, current page, page dimensions,
 * loaded page tracking, and section navigation.
 */
import { writable, derived, get } from 'svelte/store';
import { apiClient } from '$lib/api/client';

// ── Types ─────────────────────────────────────────────────────────────────────

export interface PreviewState {
	/** Active book ID for the preview. */
	bookId: number | null;
	/** Total pages in the document. */
	totalPages: number;
	/** Current visible page (1-based). */
	currentPage: number;
	/** Per-page pixel heights (0-indexed). Used for coordinate transforms. */
	pageHeights: number[];
	/** Pages that have loaded their images successfully. */
	loadedPages: Set<number>;
	/** Pages queued for lazy loading. */
	pagesToLoad: Set<number>;
	/** Current zoom level (1.0 = 100%). */
	zoom: number;
	/** Pan offset (x, y) in pixels. */
	panOffset: { x: number; y: number };
	/** Scroll position restoration. */
	scrollTop: number;
	/** Whether the user is currently panning. */
	isPanning: boolean;
}

export interface PageDimensions {
	width: number;
	height: number;
}

/**
 * Coordinate space:
 * - Page-relative: (x, y, w, h) as 0-1 fractions of page dimensions
 * - Absolute: pixel Y from document top (across all pages)
 */
export interface AbsoluteCoord {
	absoluteY: number;
	absoluteHeight: number;
	pageNumber: number;
	relativeY: number;
}

// ── Constants ─────────────────────────────────────────────────────────────────

const PLACEHOLDER_HEIGHT = 1200;
const INITIAL_PAGES_TO_LOAD = 5;
const ZOOM_MIN = 0.25;
const ZOOM_MAX = 4.0;
const ZOOM_STEP = 0.1;

// ── Store factory ─────────────────────────────────────────────────────────────

function createPreviewStore() {
	const blank: PreviewState = {
		bookId: null,
		totalPages: 0,
		currentPage: 1,
		pageHeights: [],
		loadedPages: new Set(),
		pagesToLoad: new Set(),
		zoom: 1.0,
		panOffset: { x: 0, y: 0 },
		scrollTop: 0,
		isPanning: false,
	};

	const { subscribe, set, update } = writable<PreviewState>(blank);

	// ── Scope-based scroll memory ─────────────────────────────────────────
	const scrollMemory: Map<string, { scrollTop: number; page: number }> = new Map();
	const MAX_MEMORY = 20;

	return {
		subscribe,

		/** Initialize preview for a book. */
		init(bookId: number, totalPages: number) {
			const initial = new Set<number>();
			for (let i = 0; i < Math.min(INITIAL_PAGES_TO_LOAD, totalPages); i++) {
				initial.add(i);
			}
			set({
				bookId,
				totalPages,
				currentPage: 1,
				pageHeights: Array.from({ length: totalPages }, () => PLACEHOLDER_HEIGHT),
				loadedPages: new Set(),
				pagesToLoad: initial,
				zoom: 1.0,
				panOffset: { x: 0, y: 0 },
				scrollTop: 0,
				isPanning: false,
			});
		},

		reset() {
			set(blank);
		},

		// ── Page loading ──────────────────────────────────────────────────

		/** Mark a page as loaded and record its actual height. */
		setPageLoaded(pageIndex: number, height: number) {
			update(s => {
				const newHeights = [...s.pageHeights];
				newHeights[pageIndex] = height;
				const newLoaded = new Set(s.loadedPages);
				newLoaded.add(pageIndex);
				return { ...s, pageHeights: newHeights, loadedPages: newLoaded };
			});
		},

		/** Queue pages for lazy loading (e.g., from intersection observer). */
		queuePages(pageIndices: number[]) {
			update(s => {
				const toLoad = new Set(s.pagesToLoad);
				for (const idx of pageIndices) {
					if (idx >= 0 && idx < s.totalPages) toLoad.add(idx);
				}
				return { ...s, pagesToLoad: toLoad };
			});
		},

		// ── Navigation ────────────────────────────────────────────────────

		setCurrentPage(page: number) {
			update(s => ({ ...s, currentPage: Math.max(1, Math.min(page, s.totalPages)) }));
		},

		setScrollTop(scrollTop: number) {
			update(s => ({ ...s, scrollTop }));
		},

		// ── Zoom ──────────────────────────────────────────────────────────

		zoomIn() {
			update(s => ({ ...s, zoom: Math.min(s.zoom + ZOOM_STEP, ZOOM_MAX) }));
		},

		zoomOut() {
			update(s => ({ ...s, zoom: Math.max(s.zoom - ZOOM_STEP, ZOOM_MIN) }));
		},

		setZoom(zoom: number) {
			update(s => ({ ...s, zoom: Math.max(ZOOM_MIN, Math.min(zoom, ZOOM_MAX)) }));
		},

		resetZoom() {
			update(s => ({ ...s, zoom: 1.0, panOffset: { x: 0, y: 0 } }));
		},

		// ── Pan ───────────────────────────────────────────────────────────

		setPan(x: number, y: number) {
			update(s => ({ ...s, panOffset: { x, y } }));
		},

		setPanning(isPanning: boolean) {
			update(s => ({ ...s, isPanning }));
		},

		// ── Scroll memory ─────────────────────────────────────────────────

		saveScrollPosition(scopeKey: string) {
			const state = get({ subscribe });
			scrollMemory.set(scopeKey, { scrollTop: state.scrollTop, page: state.currentPage });
			if (scrollMemory.size > MAX_MEMORY) {
				const oldest = scrollMemory.keys().next().value;
				if (oldest) scrollMemory.delete(oldest);
			}
		},

		restoreScrollPosition(scopeKey: string): { scrollTop: number; page: number } | null {
			return scrollMemory.get(scopeKey) ?? null;
		},

		// ── Coordinate transforms ─────────────────────────────────────────

		/**
		 * Convert absolute Y (pixels from document top) to page-relative coordinates.
		 * Returns the page number (1-based) and the relative Y within that page.
		 */
		absoluteToPage(absoluteY: number): { pageNumber: number; relativeY: number } {
			const state = get({ subscribe });
			let cumHeight = 0;
			for (let i = 0; i < state.pageHeights.length; i++) {
				const h = state.pageHeights[i];
				if (absoluteY < cumHeight + h) {
					return {
						pageNumber: i + 1,
						relativeY: (absoluteY - cumHeight) / h,
					};
				}
				cumHeight += h;
			}
			// Past last page — clamp to last
			const lastIdx = state.pageHeights.length - 1;
			return { pageNumber: lastIdx + 1, relativeY: 1.0 };
		},

		/**
		 * Convert page-relative Y to absolute Y (pixels from document top).
		 */
		pageToAbsolute(pageNumber: number, relativeY: number): number {
			const state = get({ subscribe });
			let cumHeight = 0;
			const idx = pageNumber - 1;
			for (let i = 0; i < Math.min(idx, state.pageHeights.length); i++) {
				cumHeight += state.pageHeights[i];
			}
			return cumHeight + (state.pageHeights[idx] ?? PLACEHOLDER_HEIGHT) * relativeY;
		},

		/** Get the page image URL for the active book. */
		getPageImageURL(pageNumber: number, dpi?: number): string {
			const state = get({ subscribe });
			if (!state.bookId) return '';
			return apiClient.getPageImageURL(state.bookId, pageNumber, dpi);
		},

		/** Get cumulative Y offset for the start of a page (0-indexed). */
		getPageTop(pageIndex: number): number {
			const state = get({ subscribe });
			let top = 0;
			for (let i = 0; i < Math.min(pageIndex, state.pageHeights.length); i++) {
				top += state.pageHeights[i];
			}
			return top;
		},

		/** Get the total document height. */
		getTotalHeight(): number {
			const state = get({ subscribe });
			return state.pageHeights.reduce((sum, h) => sum + h, 0);
		},
	};
}

export const previewStore = createPreviewStore();

// ── Derived ───────────────────────────────────────────────────────────────────

export const currentPage = derived(previewStore, ($s) => $s.currentPage);
export const zoomLevel = derived(previewStore, ($s) => $s.zoom);
export const isPreviewLoading = derived(previewStore, ($s) => $s.loadedPages.size < Math.min(3, $s.totalPages));
