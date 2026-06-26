<script lang="ts">
	/**
	 * UniversalPreview — single preview engine for all document viewing across the app.
	 *
	 * Features:
	 * - Virtualized page rendering with lazy loading
	 * - Cut overlay rendering with section type coloring
	 * - Zoom and pan support
	 * - Interactive draw/resize/move overlays (via editorStore integration)
	 * - Page height caching and scroll position memory
	 * - Crosshair cursor for draw mode
	 *
	 * Props:
	 * - bookId: the active book
	 * - pageNumbers: array of page numbers to render (allows filtered/scoped views)
	 * - cuts: cuts to overlay (filtered by caller)
	 * - editable: whether editor interactions are enabled
	 * - showBoundaries: whether to show chapter boundary markers
	 * - compact: reduced chrome for embedded use
	 */
	import { tick } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import { previewStore } from '$lib/tb/stores/previewStore';
	import { editorStore, type ResizeEdge } from '$lib/tb/stores/editorStore';
	import { cutStore } from '$lib/tb/stores/cutStore';
	import type { Cut, TreeBlockOverlay } from '$lib/api/types';

	interface Props {
		bookId: number;
		pageNumbers: number[];
		cuts?: Cut[];
		editable?: boolean;
		showBoundaries?: boolean;
		compact?: boolean;
		class?: string;
		onPageChange?: (page: number) => void;
		onCutSelect?: (cut: Cut | null) => void;
		onCutCreate?: (cut: { x: number; y: number; width: number; height: number; page: number }) => void;
		/** Content-block highlights (knowledge-tree viewer). */
		overlays?: TreeBlockOverlay[];
		activeOverlayId?: string | null;
		/** Multi-select set (marquee / shift-click). */
		selectedOverlayIds?: Set<string>;
		onOverlayClick?: (overlay: TreeBlockOverlay, additive?: boolean) => void;
		/** Direct-manipulation editing of tree overlays (move / resize / draw / delete). */
		overlaysEditable?: boolean;
		drawMode?: boolean;
		onOverlayChange?: (id: string, bbox: [number, number, number, number]) => void;
		onOverlayCreate?: (pageNumber: number, bbox: [number, number, number, number]) => void;
		onOverlayDelete?: (id: string) => void;
		/** Group move (translate a set of overlays by a normalized delta). */
		onOverlaysMove?: (ids: string[], dx: number, dy: number) => void;
		/** Marquee / shift-click multi-select result. */
		onMarqueeSelect?: (ids: string[], additive: boolean) => void;
		/** Smooth-scroll the viewport to (focusPage, focusY) whenever focusNonce changes. */
		focusPage?: number | null;
		focusY?: number;
		focusNonce?: number;
	}

	let {
		bookId,
		pageNumbers,
		cuts = [],
		editable = false,
		showBoundaries = false,
		compact = false,
		class: className = '',
		onPageChange,
		onCutSelect,
		onCutCreate,
		overlays = [],
		activeOverlayId = null,
		selectedOverlayIds = new Set(),
		onOverlayClick,
		overlaysEditable = false,
		drawMode = false,
		onOverlayChange,
		onOverlayCreate,
		onOverlayDelete,
		onOverlaysMove,
		onMarqueeSelect,
		focusPage = null,
		focusY = 0,
		focusNonce = 0,
	}: Props = $props();

	const PLACEHOLDER_HEIGHT = 1200;
	const WINDOW_BUFFER = 2;

	let scrollContainer = $state<HTMLDivElement | null>(null);
	let scrollTop = $state(0);
	let viewportHeight = $state(0);
	let pageHeights = $state<Record<number, number>>({});
	let currentPageNumber = $state<number>(pageNumbers[0] ?? 1);

	// ── Derived layout ────────────────────────────────────────────────────

	// pageHeights stores BASE (zoom-1) heights; displayed height scales with zoom
	// so layout offsets stay consistent across zoom levels (overlays stay aligned).
	function getPageHeight(pageNumber: number): number {
		return (pageHeights[pageNumber] ?? PLACEHOLDER_HEIGHT) * zoom;
	}

	let pageLayout = $derived.by(() => {
		const offsets: number[] = [];
		let cursor = 0;
		for (const pageNumber of pageNumbers) {
			offsets.push(cursor);
			cursor += getPageHeight(pageNumber);
		}
		return { offsets, totalHeight: cursor };
	});

	function findPageIndexAtOffset(offset: number): number {
		if (pageNumbers.length === 0) return -1;
		let low = 0;
		let high = pageNumbers.length - 1;
		while (low <= high) {
			const mid = Math.floor((low + high) / 2);
			const start = pageLayout.offsets[mid] ?? 0;
			const end = start + getPageHeight(pageNumbers[mid]);
			if (offset < start) high = mid - 1;
			else if (offset >= end) low = mid + 1;
			else return mid;
		}
		return Math.max(0, Math.min(pageNumbers.length - 1, low));
	}

	// ── Mounted range (viewport windowing) ────────────────────────────────

	let mountedRange = $derived.by(() => {
		if (pageNumbers.length === 0) return { start: 0, end: -1 };
		const visibleTop = Math.max(0, scrollTop - viewportHeight * 0.75);
		const visibleBottom = scrollTop + Math.max(viewportHeight, 1) * 1.75;
		return {
			start: Math.max(0, findPageIndexAtOffset(visibleTop) - WINDOW_BUFFER),
			end: Math.min(pageNumbers.length - 1, findPageIndexAtOffset(visibleBottom) + WINDOW_BUFFER),
		};
	});

	let mountedPages = $derived.by(() => {
		const mounted = new Set<number>();
		for (let i = mountedRange.start; i <= mountedRange.end; i++) {
			const pn = pageNumbers[i];
			if (pn != null) mounted.add(pn);
		}
		return mounted;
	});

	// ── Cuts per page ─────────────────────────────────────────────────────

	let cutsPerPage = $derived.by(() => {
		const map = new Map<number, Cut[]>();
		for (const cut of cuts) {
			const list = map.get(cut.page_number) ?? [];
			list.push(cut);
			map.set(cut.page_number, list);
		}
		return map;
	});

	// ── Tree overlays per page (read-only highlights) ─────────────────────
	let overlaysPerPage = $derived.by(() => {
		const map = new Map<number, TreeBlockOverlay[]>();
		for (const ov of overlays) {
			const list = map.get(ov.page_number) ?? [];
			list.push(ov);
			map.set(ov.page_number, list);
		}
		return map;
	});

	function overlayColor(role: string, active: boolean): string {
		if (active) return 'border-primary bg-primary/25 ring-2 ring-primary';
		switch (role) {
			case 'figure': return 'border-warning/70 bg-warning/15';
			case 'figure_caption':
			case 'table_caption': return 'border-warning/60 bg-warning/10';
			case 'code': return 'border-primary/60 bg-primary/12';
			case 'list_item': return 'border-info/55 bg-info/10';
			case 'definition':
			case 'theorem': return 'border-success/60 bg-success/12';
			default: return 'border-muted-foreground/45 bg-muted/10';
		}
	}

	// ── Tree-overlay direct manipulation (move / resize / draw / marquee) ──
	// Dragging uses LOCAL state for smoothness; the centralized treeStore is
	// committed once on pointer-up. Single move/resize → onOverlayChange(bbox);
	// group move → onOverlaysMove(ids, dx, dy); new box → onOverlayCreate.

	type Handle = 'nw' | 'n' | 'ne' | 'e' | 'se' | 's' | 'sw' | 'w' | 'move';
	type OvDrag = {
		id: string; handle: Handle; pageNumber: number;
		startX: number; startY: number; pageEl: HTMLElement;
		bbox: [number, number, number, number];
		group: string[]; dxN: number; dyN: number;
	};
	let ovDrag = $state<OvDrag | null>(null);
	let ovDragBbox = $state<[number, number, number, number] | null>(null);
	let ovDraw = $state<{ pageNumber: number; pageEl: HTMLElement; x0: number; y0: number; x1: number; y1: number } | null>(null);
	let marquee = $state<{ pageNumber: number; pageEl: HTMLElement; x0: number; y0: number; x1: number; y1: number; additive: boolean } | null>(null);
	let readout = $state<{ x: number; y: number; w: number; h: number } | null>(null);

	const clamp01 = (v: number) => Math.max(0, Math.min(1, v));
	const MIN_SIZE = 0.01;
	const SNAP = 0.008; // normalized snap threshold (hold Alt to disable)

	// ── Snap targets: text-line boundaries (lazy-fetched) + neighbor edges ──
	let pageLines = $state<Map<number, [number, number, number, number][]>>(new Map());
	const linesRequested = new Set<number>();
	function ensurePageLines(page: number) {
		if (linesRequested.has(page)) return;
		linesRequested.add(page);
		apiClient.getTreePageLines(bookId, page)
			.then((res) => { pageLines = new Map(pageLines).set(page, res.lines); })
			.catch(() => { linesRequested.delete(page); });
	}
	function snapXs(page: number, excludeId: string): number[] {
		const xs: number[] = [];
		for (const ov of overlaysPerPage.get(page) ?? []) { if (ov.id === excludeId) continue; xs.push(ov.x, ov.x + ov.width); }
		for (const l of pageLines.get(page) ?? []) xs.push(l[0], l[2]);
		return xs;
	}
	function snapYs(page: number, excludeId: string): number[] {
		const ys: number[] = [];
		for (const ov of overlaysPerPage.get(page) ?? []) { if (ov.id === excludeId) continue; ys.push(ov.y, ov.y + ov.height); }
		for (const l of pageLines.get(page) ?? []) ys.push(l[1], l[3]);
		return ys;
	}
	function snapVal(v: number, cands: number[]): number {
		let best = v, bestD = SNAP;
		for (const c of cands) { const d = Math.abs(c - v); if (d < bestD) { bestD = d; best = c; } }
		return best;
	}

	/** Live bbox for an overlay (drag-in-progress takes precedence; group move shifts members). */
	function liveBbox(ov: TreeBlockOverlay): [number, number, number, number] {
		if (ovDrag) {
			if (ovDrag.handle === 'move' && ovDrag.group.includes(ov.id) && ovDrag.group.length > 1) {
				const w = ov.width, h = ov.height;
				const nx = Math.max(0, Math.min(1 - w, ov.x + ovDrag.dxN));
				const ny = Math.max(0, Math.min(1 - h, ov.y + ovDrag.dyN));
				return [nx, ny, nx + w, ny + h];
			}
			if (ovDrag.id === ov.id && ovDragBbox) return ovDragBbox;
		}
		return [ov.x, ov.y, ov.x + ov.width, ov.y + ov.height];
	}

	function startOverlayDrag(e: PointerEvent, ov: TreeBlockOverlay, handle: Handle) {
		if (!overlaysEditable) return;
		e.preventDefault();
		e.stopPropagation();
		const pageEl = (e.currentTarget as HTMLElement).closest('[data-page-render]') as HTMLElement | null;
		if (!pageEl) return;
		ensurePageLines(ov.page_number);
		const group = (handle === 'move' && selectedOverlayIds.has(ov.id) && selectedOverlayIds.size > 1)
			? [...selectedOverlayIds] : [ov.id];
		ovDrag = {
			id: ov.id, handle, pageNumber: ov.page_number,
			startX: e.clientX, startY: e.clientY, pageEl,
			bbox: [ov.x, ov.y, ov.x + ov.width, ov.y + ov.height],
			group, dxN: 0, dyN: 0,
		};
		ovDragBbox = ovDrag.bbox;
		readout = { x: ov.x, y: ov.y, w: ov.width, h: ov.height };
		if (group.length === 1) onOverlayClick?.(ov, e.shiftKey);
	}

	function applyDrag(e: PointerEvent) {
		if (!ovDrag) return;
		const rect = ovDrag.pageEl.getBoundingClientRect(); // re-query live so mid-drag scroll stays exact
		const dx = (e.clientX - ovDrag.startX) / rect.width;
		const dy = (e.clientY - ovDrag.startY) / rect.height;
		const h = ovDrag.handle;
		const noSnap = e.altKey;
		if (h === 'move') {
			if (ovDrag.group.length > 1) {
				ovDrag = { ...ovDrag, dxN: dx, dyN: dy };
				return;
			}
			let [x0, y0, x1, y1] = ovDrag.bbox;
			const w = x1 - x0, ht = y1 - y0;
			let nx0 = clamp01(x0 + dx), ny0 = clamp01(y0 + dy);
			if (!noSnap) { nx0 = snapVal(nx0, snapXs(ovDrag.pageNumber, ovDrag.id)); ny0 = snapVal(ny0, snapYs(ovDrag.pageNumber, ovDrag.id)); }
			nx0 = Math.min(nx0, 1 - w); ny0 = Math.min(ny0, 1 - ht);
			ovDragBbox = [nx0, ny0, nx0 + w, ny0 + ht];
		} else {
			let [x0, y0, x1, y1] = ovDrag.bbox;
			const csx = snapXs(ovDrag.pageNumber, ovDrag.id);
			const csy = snapYs(ovDrag.pageNumber, ovDrag.id);
			if (h.includes('w')) { x0 = clamp01(x0 + dx); if (!noSnap) x0 = snapVal(x0, csx); }
			if (h.includes('e')) { x1 = clamp01(x1 + dx); if (!noSnap) x1 = snapVal(x1, csx); }
			if (h.includes('n')) { y0 = clamp01(y0 + dy); if (!noSnap) y0 = snapVal(y0, csy); }
			if (h.includes('s')) { y1 = clamp01(y1 + dy); if (!noSnap) y1 = snapVal(y1, csy); }
			if (x1 - x0 < MIN_SIZE) { if (h.includes('w')) x0 = x1 - MIN_SIZE; else x1 = x0 + MIN_SIZE; }
			if (y1 - y0 < MIN_SIZE) { if (h.includes('n')) y0 = y1 - MIN_SIZE; else y1 = y0 + MIN_SIZE; }
			ovDragBbox = [x0, y0, x1, y1];
		}
		if (ovDragBbox) readout = { x: ovDragBbox[0], y: ovDragBbox[1], w: ovDragBbox[2] - ovDragBbox[0], h: ovDragBbox[3] - ovDragBbox[1] };
	}

	function endDrag() {
		if (ovDrag) {
			if (ovDrag.handle === 'move' && ovDrag.group.length > 1) {
				if (ovDrag.dxN || ovDrag.dyN) onOverlaysMove?.(ovDrag.group, ovDrag.dxN, ovDrag.dyN);
			} else if (ovDragBbox) {
				// Only commit a real change — a plain click (no movement) must not
				// push an undo entry or trigger a save.
				const b0 = ovDrag.bbox, b1 = ovDragBbox;
				const moved = b0[0] !== b1[0] || b0[1] !== b1[1] || b0[2] !== b1[2] || b0[3] !== b1[3];
				if (moved) onOverlayChange?.(ovDrag.id, b1);
			}
		}
		ovDrag = null;
		ovDragBbox = null;
		readout = null;
	}

	function startDraw(e: PointerEvent, pageNumber: number) {
		const pageEl = e.currentTarget as HTMLElement;
		const rect = pageEl.getBoundingClientRect();
		const x = clamp01((e.clientX - rect.left) / rect.width);
		const y = clamp01((e.clientY - rect.top) / rect.height);
		ovDraw = { pageNumber, pageEl, x0: x, y0: y, x1: x, y1: y };
	}

	function applyDraw(e: PointerEvent) {
		if (!ovDraw) return;
		const rect = ovDraw.pageEl.getBoundingClientRect();
		ovDraw = { ...ovDraw, x1: clamp01((e.clientX - rect.left) / rect.width), y1: clamp01((e.clientY - rect.top) / rect.height) };
	}

	function endDraw() {
		if (ovDraw) {
			const x0 = Math.min(ovDraw.x0, ovDraw.x1), x1 = Math.max(ovDraw.x0, ovDraw.x1);
			const y0 = Math.min(ovDraw.y0, ovDraw.y1), y1 = Math.max(ovDraw.y0, ovDraw.y1);
			if (x1 - x0 >= MIN_SIZE && y1 - y0 >= MIN_SIZE) onOverlayCreate?.(ovDraw.pageNumber, [x0, y0, x1, y1]);
			ovDraw = null;
		}
	}

	// Marquee multi-select (drag on empty canvas in select mode)
	function startMarquee(e: PointerEvent, pageNumber: number) {
		const pageEl = e.currentTarget as HTMLElement;
		const rect = pageEl.getBoundingClientRect();
		const x = clamp01((e.clientX - rect.left) / rect.width);
		const y = clamp01((e.clientY - rect.top) / rect.height);
		marquee = { pageNumber, pageEl, x0: x, y0: y, x1: x, y1: y, additive: e.shiftKey };
	}

	function applyMarquee(e: PointerEvent) {
		if (!marquee) return;
		const rect = marquee.pageEl.getBoundingClientRect();
		marquee = { ...marquee, x1: clamp01((e.clientX - rect.left) / rect.width), y1: clamp01((e.clientY - rect.top) / rect.height) };
	}

	function endMarquee() {
		if (!marquee) return;
		const x0 = Math.min(marquee.x0, marquee.x1), x1 = Math.max(marquee.x0, marquee.x1);
		const y0 = Math.min(marquee.y0, marquee.y1), y1 = Math.max(marquee.y0, marquee.y1);
		if (x1 - x0 > 0.005 || y1 - y0 > 0.005) {
			const hit: string[] = [];
			for (const ov of overlaysPerPage.get(marquee.pageNumber) ?? []) {
				if (ov.x < x1 && ov.x + ov.width > x0 && ov.y < y1 && ov.y + ov.height > y0) hit.push(ov.id);
			}
			onMarqueeSelect?.(hit, marquee.additive);
		}
		marquee = null;
	}

	/** Empty-canvas pointerdown: pan (space/middle) bubbles to the container; else draw or marquee. */
	function handlePagePointerDown(e: PointerEvent, pageNumber: number) {
		if (!overlaysEditable) return;
		if (e.button === 1 || spaceHeld) return; // pan — let it bubble to the scroll container
		if (e.button !== 0) return;
		if (drawMode) startDraw(e, pageNumber);
		else startMarquee(e, pageNumber);
	}

	// ── Pan + zoom (Figma/Adobe-style canvas navigation) ──────────────────
	let spaceHeld = $state(false);
	let panning = $state(false);
	let panStart = { x: 0, y: 0, sl: 0, st: 0 };

	function onContainerPointerDown(e: PointerEvent) {
		if (!scrollContainer) return;
		if (e.button === 1 || (spaceHeld && e.button === 0)) {
			e.preventDefault();
			panning = true;
			panStart = { x: e.clientX, y: e.clientY, sl: scrollContainer.scrollLeft, st: scrollContainer.scrollTop };
		}
	}

	function zoomAt(next: number, clientX: number, clientY: number) {
		const c = scrollContainer;
		const clamped = Math.max(0.3, Math.min(4, next));
		if (!c) { previewStore.setZoom(clamped); return; }
		const rect = c.getBoundingClientRect();
		const px = clientX - rect.left + c.scrollLeft;
		const py = clientY - rect.top + c.scrollTop;
		const ratio = clamped / zoom;
		previewStore.setZoom(clamped);
		tick().then(() => {
			c.scrollLeft = px * ratio - (clientX - rect.left);
			c.scrollTop = py * ratio - (clientY - rect.top);
		});
	}

	function onWheel(e: WheelEvent) {
		if (!(e.metaKey || e.ctrlKey)) return; // plain scroll = normal scrolling
		e.preventDefault();
		zoomAt(zoom * Math.exp(-e.deltaY * 0.0015), e.clientX, e.clientY);
	}

	function zoomToFit() {
		const c = scrollContainer;
		if (!c) return;
		const avail = c.clientWidth - 32; // px-4 column padding
		previewStore.setZoom(Math.max(0.3, Math.min(4, avail / 1024))); // 1024px = 64rem base column
	}

	function zoomToSelection() {
		const ov = overlays.find((o) => o.id === activeOverlayId);
		if (!ov || !scrollContainer) { zoomToFit(); return; }
		previewStore.setZoom(1.8);
		tick().then(() => {
			const idx = pageNumbers.indexOf(ov.page_number);
			if (idx < 0) return;
			const top = (pageLayout.offsets[idx] ?? 0) + (ov.y + ov.height / 2) * getPageHeight(ov.page_number);
			scrollContainer!.scrollTo({ top: Math.max(0, top - scrollContainer!.clientHeight / 2), behavior: 'smooth' });
		});
	}

	const HANDLES: { h: Handle; cls: string; cursor: string }[] = [
		{ h: 'nw', cls: '-top-1 -left-1', cursor: 'nwse-resize' },
		{ h: 'n', cls: '-top-1 left-1/2 -translate-x-1/2', cursor: 'ns-resize' },
		{ h: 'ne', cls: '-top-1 -right-1', cursor: 'nesw-resize' },
		{ h: 'e', cls: 'top-1/2 -right-1 -translate-y-1/2', cursor: 'ew-resize' },
		{ h: 'se', cls: '-bottom-1 -right-1', cursor: 'nwse-resize' },
		{ h: 's', cls: '-bottom-1 left-1/2 -translate-x-1/2', cursor: 'ns-resize' },
		{ h: 'sw', cls: '-bottom-1 -left-1', cursor: 'nesw-resize' },
		{ h: 'w', cls: 'top-1/2 -left-1 -translate-y-1/2', cursor: 'ew-resize' },
	];

	// Global pointer + keyboard wiring for the canvas interactions above.
	$effect(() => {
		if (typeof window === 'undefined') return;
		const move = (e: PointerEvent) => {
			if (panning && scrollContainer) {
				scrollContainer.scrollLeft = panStart.sl - (e.clientX - panStart.x);
				scrollContainer.scrollTop = panStart.st - (e.clientY - panStart.y);
			} else if (ovDrag) applyDrag(e);
			else if (ovDraw) applyDraw(e);
			else if (marquee) applyMarquee(e);
		};
		const up = () => {
			panning = false;
			if (ovDrag) endDrag();
			if (ovDraw) endDraw();
			if (marquee) endMarquee();
		};
		window.addEventListener('pointermove', move);
		window.addEventListener('pointerup', up);
		return () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); };
	});

	$effect(() => {
		if (typeof window === 'undefined' || !overlaysEditable) return;
		const isTyping = (t: EventTarget | null) => {
			const el = t as HTMLElement | null;
			return !!el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.isContentEditable);
		};
		const onKey = (e: KeyboardEvent) => {
			if (isTyping(e.target)) return;
			if (e.code === 'Space' && !spaceHeld) { spaceHeld = true; e.preventDefault(); }
			if (e.shiftKey && (e.key === 'F' || e.key === 'f')) { e.preventDefault(); zoomToFit(); }
			if (e.shiftKey && (e.key === '@' || e.code === 'Digit2')) { e.preventDefault(); zoomToSelection(); }
			if ((e.metaKey || e.ctrlKey) && (e.key === '=' || e.key === '+')) { e.preventDefault(); previewStore.zoomIn(); }
			if ((e.metaKey || e.ctrlKey) && e.key === '-') { e.preventDefault(); previewStore.zoomOut(); }
			if ((e.metaKey || e.ctrlKey) && e.key === '0') { e.preventDefault(); previewStore.resetZoom(); }
		};
		const onKeyUp = (e: KeyboardEvent) => { if (e.code === 'Space') spaceHeld = false; };
		window.addEventListener('keydown', onKey);
		window.addEventListener('keyup', onKeyUp);
		return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('keyup', onKeyUp); };
	});

	// ── Imperative scroll-to-page (knowledge-tree navigation) ─────────────
	function scrollToFocus() {
		if (focusPage == null || !scrollContainer) return;
		const idx = pageNumbers.indexOf(focusPage);
		if (idx < 0) return;
		const top = (pageLayout.offsets[idx] ?? 0) + (focusY ?? 0) * getPageHeight(focusPage);
		scrollContainer.scrollTo({ top: Math.max(0, top - 24), behavior: 'smooth' });
	}

	$effect(() => {
		// Track focusNonce/focusPage/focusY so a new click re-scrolls even to the same page.
		void focusNonce;
		void focusPage;
		void focusY;
		tick().then(scrollToFocus);
	});

	// ── Editor state reads ────────────────────────────────────────────────

	let editor = $derived($editorStore);
	let zoom = $derived($previewStore.zoom);

	// ── Event handlers ────────────────────────────────────────────────────

	function handleScroll() {
		if (!scrollContainer) return;
		scrollTop = scrollContainer.scrollTop;
		viewportHeight = scrollContainer.clientHeight;
		const nearestIdx = findPageIndexAtOffset(scrollTop + viewportHeight * 0.35);
		const page = pageNumbers[nearestIdx] ?? currentPageNumber;
		if (page !== currentPageNumber) {
			currentPageNumber = page;
			previewStore.setCurrentPage(page);
			onPageChange?.(page);
		}
	}

	function onImageLoad(pageNumber: number, img: HTMLImageElement) {
		const base = (img.getBoundingClientRect().height || PLACEHOLDER_HEIGHT) / (zoom || 1);
		if (pageHeights[pageNumber] === base) return;
		pageHeights = { ...pageHeights, [pageNumber]: base };
		previewStore.setPageLoaded(pageNumber - 1, base);
	}

	// ── Cut interaction handlers ──────────────────────────────────────────

	function getPageRelativeCoords(event: MouseEvent, pageNumber: number): { x: number; y: number } | null {
		const pageEl = (event.currentTarget as HTMLElement).closest('[data-page-render]');
		if (!pageEl) return null;
		const rect = pageEl.getBoundingClientRect();
		return {
			x: Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)),
			y: Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height)),
		};
	}

	function handlePageMouseDown(event: MouseEvent, pageNumber: number) {
		if (!editable || !editor.enabled) return;

		if (editor.tool === 'draw') {
			const coords = getPageRelativeCoords(event, pageNumber);
			if (!coords) return;
			event.preventDefault();
			editorStore.startDraw(coords.x, coords.y, pageNumber);
		}
	}

	function handlePageMouseMove(event: MouseEvent, pageNumber: number) {
		if (!editable || !editor.enabled) return;

		const coords = getPageRelativeCoords(event, pageNumber);
		if (!coords) return;

		if (editor.tool === 'draw' || editor.showCrosshair) {
			editorStore.setCursor(coords.x, coords.y);
		}

		if (editor.draw.active) {
			editorStore.updateDraw(coords.x, coords.y, pageNumber);
		}

		if (editor.resize.active && editor.resize.cutId != null && editor.resize.originalGeometry) {
			const cut = cuts.find(c => c.id === editor.resize.cutId);
			if (cut && cut.page_number === pageNumber) {
				const og = editor.resize.originalGeometry;
				const updates: Partial<Cut> = {};

				switch (editor.resize.edge) {
					case 'top':
						updates.y = editorStore.snap(coords.y);
						updates.height = og.y + og.height - (updates.y as number);
						break;
					case 'bottom':
						updates.height = editorStore.snap(coords.y) - og.y;
						break;
					case 'left':
						updates.x = editorStore.snap(coords.x);
						updates.width = og.x + og.width - (updates.x as number);
						break;
					case 'right':
						updates.width = editorStore.snap(coords.x) - og.x;
						break;
				}

				if ((updates.width ?? og.width) > 0.01 && (updates.height ?? og.height) > 0.005) {
					cutStore.updateCut(cut.id, updates);
				}
			}
		}

		if (editor.move.active && editor.move.cutId != null) {
			const cut = cuts.find(c => c.id === editor.move.cutId);
			if (cut) {
				cutStore.updateCut(cut.id, {
					x: editorStore.snap(coords.x - editor.move.offsetX),
					y: editorStore.snap(coords.y - editor.move.offsetY),
				});
			}
		}
	}

	function handlePageMouseUp(event: MouseEvent, pageNumber: number) {
		if (!editable || !editor.enabled) return;

		if (editor.draw.active) {
			const result = editorStore.finishDraw();
			if (result) {
				onCutCreate?.(result);
			}
		}

		if (editor.resize.active) {
			editorStore.finishResize();
		}

		if (editor.move.active) {
			editorStore.finishMove();
		}
	}

	function handleCutClick(event: MouseEvent, cut: Cut) {
		if (!editable || !editor.enabled) return;
		event.stopPropagation();

		if (editor.tool === 'select') {
			editorStore.selectCut(cut.id, event.shiftKey);
			onCutSelect?.(cut);
		}
	}

	function handleCutResizeStart(event: MouseEvent, cut: Cut, edge: ResizeEdge) {
		if (!editable || !editor.enabled) return;
		event.stopPropagation();
		event.preventDefault();
		editorStore.startResize(cut.id, edge, {
			x: cut.x, y: cut.y, width: cut.width, height: cut.height,
		});
	}

	function handleCutMoveStart(event: MouseEvent, cut: Cut) {
		if (!editable || !editor.enabled || editor.tool !== 'select') return;
		event.stopPropagation();
		event.preventDefault();

		const pageEl = (event.currentTarget as HTMLElement).closest('[data-page-render]');
		if (!pageEl) return;
		const rect = pageEl.getBoundingClientRect();
		const relX = (event.clientX - rect.left) / rect.width;
		const relY = (event.clientY - rect.top) / rect.height;

		editorStore.startMove(cut.id, relX - cut.x, relY - cut.y, cut.x, cut.y);
	}

	function handleKeydown(event: KeyboardEvent) {
		if (!editable) return;
		const target = event.target as HTMLElement | null;
		if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) return;

		if (event.key === 'Escape') {
			event.preventDefault();
			editorStore.deselectAll();
			editorStore.cancelDraw();
			editorStore.cancelResize();
			editorStore.cancelMove();
		}

		if ((event.key === 'Delete' || event.key === 'Backspace') && editor.selectedIds.size > 0) {
			event.preventDefault();
			for (const id of editor.selectedIds) {
				cutStore.deleteCut(id);
			}
			editorStore.deselectAll();
		}

		// Undo/Redo
		if ((event.metaKey || event.ctrlKey) && event.key === 'z' && !event.shiftKey) {
			event.preventDefault();
			cutStore.undo();
		}
		if ((event.metaKey || event.ctrlKey) && event.key === 'z' && event.shiftKey) {
			event.preventDefault();
			cutStore.redo();
		}

		// Tool shortcuts
		if (event.key === 'v') editorStore.setTool('select');
		if (event.key === 'd') editorStore.setTool('draw');
		if (event.key === 'h') editorStore.setTool('pan');
	}

	function getCutColor(cut: Cut): string {
		if (editor.selectedIds.has(cut.id)) return 'border-primary bg-primary/20';
		switch (cut.section_type) {
			case 'front': return 'border-primary/60 bg-primary/15';
			case 'back': return 'border-success/60 bg-success/15';
			case 'exclude': return 'border-destructive/60 bg-destructive/15';
			default: return 'border-muted-foreground/40 bg-muted/10';
		}
	}

	// ── Init ──────────────────────────────────────────────────────────────

	$effect(() => {
		if (!scrollContainer) return;
		viewportHeight = scrollContainer.clientHeight;
		const observer = new ResizeObserver(() => {
			viewportHeight = scrollContainer?.clientHeight ?? 0;
		});
		observer.observe(scrollContainer);
		return () => observer.disconnect();
	});

	$effect(() => {
		if (typeof window === 'undefined' || !editable) return;
		window.addEventListener('keydown', handleKeydown);
		return () => window.removeEventListener('keydown', handleKeydown);
	});
</script>

<div class="relative flex h-full min-h-[24rem] flex-col overflow-hidden rounded-2xl border bg-card shadow-sm {className}">
	{#if !compact}
		<div class="flex items-center justify-between border-b bg-muted/20 px-4 py-2">
			<div class="flex items-center gap-2 text-xs text-muted-foreground">
				<span class="rounded-full border bg-background px-2 py-0.5 font-medium">
					Page {currentPageNumber}
				</span>
				<span>{pageNumbers.length} page{pageNumbers.length === 1 ? '' : 's'}</span>
				{#if cuts.length > 0}
					<span class="rounded-full bg-primary/10 px-2 py-0.5 text-primary">
						{cuts.length} cut{cuts.length === 1 ? '' : 's'}
					</span>
				{/if}
			</div>

			{#if editable}
				<div class="flex items-center gap-1">
					<button
						type="button"
						class="rounded px-2 py-1 text-xs font-medium transition {editor.tool === 'select' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted'}"
						onclick={() => editorStore.setTool('select')}
						title="Select tool (V)"
					>Select</button>
					<button
						type="button"
						class="rounded px-2 py-1 text-xs font-medium transition {editor.tool === 'draw' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted'}"
						onclick={() => editorStore.setTool('draw')}
						title="Draw tool (D)"
					>Draw</button>
					<span class="mx-1 h-4 w-px bg-border"></span>
					<button
						type="button"
						class="rounded px-1.5 py-1 text-xs text-muted-foreground hover:bg-muted"
						onclick={() => previewStore.zoomOut()}
						title="Zoom out"
					>−</button>
					<span class="min-w-[3rem] text-center text-xs text-muted-foreground">
						{Math.round(zoom * 100)}%
					</span>
					<button
						type="button"
						class="rounded px-1.5 py-1 text-xs text-muted-foreground hover:bg-muted"
						onclick={() => previewStore.zoomIn()}
						title="Zoom in"
					>+</button>
				</div>
			{/if}
		</div>
	{/if}

	{#if pageNumbers.length === 0}
		<div class="flex flex-1 items-center justify-center text-sm text-muted-foreground">
			No pages to preview.
		</div>
	{:else}
		<div
			bind:this={scrollContainer}
			class="relative min-h-0 flex-1 overflow-auto bg-muted/10 {spaceHeld ? 'cursor-grab' : ''} {panning ? 'cursor-grabbing' : ''}"
			onscroll={handleScroll}
			onwheel={onWheel}
			onpointerdown={onContainerPointerDown}
			role="region"
			aria-label="Document preview"
		>
			<div
				class="mx-auto flex flex-col gap-3 px-4 py-4"
				style="width: {64 * zoom}rem; max-width: {zoom <= 1 ? '100%' : 'none'};"
			>
				{#each pageNumbers as pageNumber, idx (pageNumber)}
					{@const pageCuts = cutsPerPage.get(pageNumber) ?? []}
					{@const isCurrentPage = currentPageNumber === pageNumber}

					<div class="space-y-1" data-page={pageNumber}>
						<div class="flex items-center gap-2 px-1 text-xs">
							<span class="rounded-full border bg-background px-2 py-0.5 font-medium">
								Page {pageNumber}
							</span>
							{#if isCurrentPage}
								<span class="rounded-full bg-info/10 px-2 py-0.5 font-medium text-info">
									Reading
								</span>
							{/if}
						</div>

						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div
							class="relative overflow-hidden rounded-xl border bg-background shadow-sm transition-colors
								{isCurrentPage ? 'border-info/40 ring-1 ring-info/15' : 'border-border'}"
							data-page-render={pageNumber}
							onmousedown={(e) => handlePageMouseDown(e, pageNumber)}
							onmousemove={(e) => handlePageMouseMove(e, pageNumber)}
							onmouseup={(e) => handlePageMouseUp(e, pageNumber)}
							onpointerdown={(e) => handlePagePointerDown(e, pageNumber)}
							style="cursor: {spaceHeld ? 'grab' : (overlaysEditable && drawMode) || (editable && editor.tool === 'draw') ? 'crosshair' : 'default'};"
						>
							{#if mountedPages.has(pageNumber)}
								<img
									src={apiClient.getPageImageURL(bookId, pageNumber)}
									alt="PDF page {pageNumber}"
									class="block w-full bg-white"
									loading="lazy"
									decoding="async"
									onload={(e) => onImageLoad(pageNumber, e.currentTarget as HTMLImageElement)}
								/>
							{:else}
								<div
									class="w-full bg-muted/50"
									style="height: {getPageHeight(pageNumber)}px"
								></div>
							{/if}

							<!-- Cut overlays -->
							{#each pageCuts as cut (cut.id)}
								<!-- svelte-ignore a11y_no_static_element_interactions -->
								<div
									class="absolute border-2 transition-colors {getCutColor(cut)}"
									style="left: {cut.x * 100}%; top: {cut.y * 100}%; width: {cut.width * 100}%; height: {cut.height * 100}%;"
									onmousedown={(e) => handleCutClick(e, cut)}
									role="button"
									tabindex="0"
								>
									<!-- Section type badge -->
									<span class="absolute -top-5 left-0 rounded px-1 py-0.5 text-[10px] font-medium leading-none
										{cut.section_type === 'front' ? 'bg-primary text-primary-foreground' : cut.section_type === 'back' ? 'bg-success text-success-foreground' : 'bg-destructive text-destructive-foreground'}">
										{cut.section_type}
										{#if cut.label}· {cut.label}{/if}
									</span>

									{#if editable && editor.enabled}
										<!-- Resize handles -->
										<!-- svelte-ignore a11y_no_static_element_interactions -->
										<div class="absolute -top-1 left-0 right-0 h-2 cursor-n-resize"
											onmousedown={(e) => handleCutResizeStart(e, cut, 'top')}></div>
										<!-- svelte-ignore a11y_no_static_element_interactions -->
										<div class="absolute -bottom-1 left-0 right-0 h-2 cursor-s-resize"
											onmousedown={(e) => handleCutResizeStart(e, cut, 'bottom')}></div>
										<!-- svelte-ignore a11y_no_static_element_interactions -->
										<div class="absolute -left-1 top-0 bottom-0 w-2 cursor-w-resize"
											onmousedown={(e) => handleCutResizeStart(e, cut, 'left')}></div>
										<!-- svelte-ignore a11y_no_static_element_interactions -->
										<div class="absolute -right-1 top-0 bottom-0 w-2 cursor-e-resize"
											onmousedown={(e) => handleCutResizeStart(e, cut, 'right')}></div>

										<!-- Move handle (center) -->
										<!-- svelte-ignore a11y_no_static_element_interactions -->
										<div class="absolute inset-2 cursor-move"
											onmousedown={(e) => handleCutMoveStart(e, cut)}></div>
									{/if}
								</div>
							{/each}

						<!-- Tree content-block overlays (direct-manipulation when overlaysEditable) -->
						{#each (overlaysPerPage.get(pageNumber) ?? []) as ov (ov.id)}
							{@const [ox, oy, ox1, oy1] = liveBbox(ov)}
							{@const ow = ox1 - ox}
							{@const oh = oy1 - oy}
							{@const isActive = ov.id === activeOverlayId}
							{@const isSelected = selectedOverlayIds.has(ov.id)}
							{@const isDragging = ovDrag?.id === ov.id || (ovDrag?.handle === 'move' && ovDrag.group.includes(ov.id))}
							<!-- svelte-ignore a11y_no_static_element_interactions a11y_click_events_have_key_events -->
							<div
								class="absolute border-2 {overlayColor(ov.role, isActive)}
									{isSelected && !isActive ? 'ring-2 ring-primary/60' : ''}
									{isDragging ? '' : 'transition-colors'}
									{!overlaysEditable ? 'cursor-pointer' : spaceHeld ? 'cursor-grab' : drawMode ? 'cursor-crosshair' : 'cursor-move'}"
								style="left: {ox * 100}%; top: {oy * 100}%; width: {ow * 100}%; height: {oh * 100}%;
									{isDragging ? 'transition: none;' : ''}"
								title="{ov.role}{ov.label ? ' · ' + ov.label : ''}"
								onclick={(e) => onOverlayClick?.(ov, e.shiftKey)}
								onpointerdown={(e) => { if (overlaysEditable && !drawMode && !spaceHeld && e.button === 0) startOverlayDrag(e, ov, 'move'); }}
								role="button"
								tabindex="0"
							>
								<span class="absolute -top-4 left-0 max-w-[120px] truncate rounded bg-foreground/75 px-1 py-0.5 text-[9px] font-medium leading-none text-background">
									{ov.role}{ov.label ? ' · ' + ov.label : ''}
								</span>

								{#if overlaysEditable && (isActive || (isSelected && selectedOverlayIds.size === 1)) && !drawMode}
									{#each HANDLES as { h, cls, cursor }}
										<!-- svelte-ignore a11y_no_static_element_interactions -->
										<div
											class="absolute h-2.5 w-2.5 rounded-sm border-2 border-primary bg-background {cls}"
											style="cursor: {cursor};"
											onpointerdown={(e) => { e.stopPropagation(); startOverlayDrag(e, ov, h); }}
										></div>
									{/each}
								{/if}
							</div>
						{/each}

						<!-- Marquee selection rect -->
						{#if marquee && marquee.pageNumber === pageNumber}
							{@const mx = Math.min(marquee.x0, marquee.x1)}
							{@const my = Math.min(marquee.y0, marquee.y1)}
							{@const mw = Math.abs(marquee.x1 - marquee.x0)}
							{@const mh = Math.abs(marquee.y1 - marquee.y0)}
							<div
								class="pointer-events-none absolute border border-primary/70 bg-primary/10"
								style="left: {mx * 100}%; top: {my * 100}%; width: {mw * 100}%; height: {mh * 100}%;"
							></div>
						{/if}

						<!-- Live coordinate readout (during drag/resize) -->
						{#if readout && ovDrag && ovDrag.pageNumber === pageNumber}
							<div
								class="pointer-events-none absolute z-10 rounded bg-foreground/85 px-1.5 py-0.5 font-mono text-[9px] leading-tight text-background"
								style="left: {readout.x * 100}%; top: calc({readout.y * 100}% - 1.1rem);"
							>
								x {readout.x.toFixed(3)} · y {readout.y.toFixed(3)} · w {readout.w.toFixed(3)} · h {readout.h.toFixed(3)}
							</div>
						{/if}

						<!-- Draw-new-block preview (overlaysEditable + drawMode) -->
						{#if overlaysEditable && drawMode && ovDraw && ovDraw.pageNumber === pageNumber}
							{@const dx = Math.min(ovDraw.x0, ovDraw.x1)}
							{@const dy = Math.min(ovDraw.y0, ovDraw.y1)}
							{@const dw = Math.abs(ovDraw.x1 - ovDraw.x0)}
							{@const dh = Math.abs(ovDraw.y1 - ovDraw.y0)}
							<div
								class="pointer-events-none absolute border-2 border-dashed border-success bg-success/10"
								style="left: {dx * 100}%; top: {dy * 100}%; width: {dw * 100}%; height: {dh * 100}%;"
							></div>
						{/if}

							<!-- Draw preview overlay (cuts) -->
							{#if editable && editor.draw.active && editor.draw.startPage === pageNumber}
								{@const dx = Math.min(editor.draw.startX, editor.draw.currentX)}
								{@const dy = Math.min(editor.draw.startY, editor.draw.currentY)}
								{@const dw = Math.abs(editor.draw.currentX - editor.draw.startX)}
								{@const dh = Math.abs(editor.draw.currentY - editor.draw.startY)}
								<div
									class="absolute border-2 border-dashed border-primary bg-primary/10 pointer-events-none"
									style="left: {dx * 100}%; top: {dy * 100}%; width: {dw * 100}%; height: {dh * 100}%;"
								></div>
							{/if}

							<!-- Crosshair cursor -->
							{#if editable && editor.showCrosshair && editor.cursorX != null && editor.cursorY != null}
								<div class="pointer-events-none absolute inset-0">
									<div class="absolute bg-primary/30" style="left: 0; right: 0; top: {editor.cursorY * 100}%; height: 1px;"></div>
									<div class="absolute bg-primary/30" style="top: 0; bottom: 0; left: {editor.cursorX * 100}%; width: 1px;"></div>
								</div>
							{/if}
						</div>
					</div>
				{/each}
			</div>
		</div>

		{#if overlaysEditable}
			<!-- Floating canvas controls (Figma-style) -->
			<div class="absolute bottom-3 right-3 flex items-center gap-1 rounded-lg border bg-background/95 px-1.5 py-1 text-xs shadow-md backdrop-blur">
				<button type="button" class="rounded px-1.5 py-0.5 text-muted-foreground hover:bg-muted" onclick={() => previewStore.zoomOut()} title="Zoom out (⌘−)">−</button>
				<button type="button" class="min-w-[3rem] rounded px-1 py-0.5 text-center tabular-nums hover:bg-muted" onclick={() => previewStore.resetZoom()} title="Reset zoom (⌘0)">{Math.round(zoom * 100)}%</button>
				<button type="button" class="rounded px-1.5 py-0.5 text-muted-foreground hover:bg-muted" onclick={() => previewStore.zoomIn()} title="Zoom in (⌘+)">+</button>
				<span class="mx-0.5 h-4 w-px bg-border"></span>
				<button type="button" class="rounded px-1.5 py-0.5 text-muted-foreground hover:bg-muted" onclick={zoomToFit} title="Fit width (⇧F)">Fit</button>
				<button type="button" class="rounded px-1.5 py-0.5 text-muted-foreground hover:bg-muted disabled:opacity-40" onclick={zoomToSelection} disabled={!activeOverlayId} title="Zoom to selection (⇧2)">⊙</button>
			</div>
		{/if}
	{/if}
</div>
