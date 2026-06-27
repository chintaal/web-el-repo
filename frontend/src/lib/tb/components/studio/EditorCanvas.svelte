<script lang="ts">
	/**
	 * EditorCanvas — the centre of the studio editor.
	 *
	 * Continuous-scroll PDF column with cut overlays drawn in absolute-Y space so
	 * cuts can span page boundaries. Wired to cutStore (data) + editorStore (tool /
	 * selection). Drawing is gated on the Draw tool; selection + resize work in any
	 * tool. The transient proposed layer (tool-run output) renders as ghost boxes.
	 *
	 * Pointer/coordinate logic harvested from /tb/ankify; coordinate math lives in
	 * ./canvas/coords.ts so every tool shares one implementation.
	 */
	import { untrack } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import type { Cut } from '$lib/api/types';
	import { cutStore, allCuts } from '$lib/tb/stores/cutStore';
	import { editorStore, type DrawMode } from '$lib/tb/stores/editorStore';
	import { proposedCuts } from '$lib/tb/stores/cutStore';
	import {
		toAbsoluteY,
		toPageCoordinates,
		cutAbsoluteTop,
		cutAbsoluteHeight,
		checkOverlap
	} from './canvas/coords';

	interface Props {
		bookId: number;
		totalPages: number;
	}
	let { bookId, totalPages }: Props = $props();

	// ── Store-derived state ───────────────────────────────────────────────
	let cuts = $derived($allCuts);
	let editor = $derived($editorStore);
	let proposed = $derived($proposedCuts);
	let drawMode = $derived<DrawMode>(editor.drawMode);

	// ── Continuous-scroll state ───────────────────────────────────────────
	let scrollContainer = $state<HTMLDivElement | null>(null);
	let pdfContentRef = $state<HTMLDivElement | null>(null);
	let pageHeights = $state<number[]>([]);
	let pagesToLoad = $state<Set<number>>(new Set([0, 1, 2, 3, 4]));
	let loadedPages = $state<Set<number>>(new Set());

	// ── Selection / draw state ────────────────────────────────────────────
	let selectionStart = $state<number | null>(null);
	let currentMouseY = $state<number | null>(null);
	let isSelecting = $state(false);
	let clickStart = $state<{ y: number; time: number } | null>(null);
	let cursorX = $state<number | null>(null);
	let cursorY = $state<number | null>(null);
	let cursorClientX = $state<number | null>(null);
	let cursorClientY = $state<number | null>(null);

	// ── Live resize state (template reads this for drag preview) ──────────
	let resizeDrag = $state<{
		cutId: number;
		edge: 'top' | 'bottom';
		absolute_y: number;
		absolute_height: number;
		lastMouseY: number;
	} | null>(null);

	let pageImages = $derived(
		Array.from({ length: totalPages }, (_, i) => ({
			number: i + 1,
			imageUrl: apiClient.getPageImageURL(bookId, i + 1)
		}))
	);

	let sortedCuts = $derived.by(() =>
		[...cuts].sort((a, b) => cutAbsoluteTop(pageHeights, a) - cutAbsoluteTop(pageHeights, b))
	);

	function clamp(value: number, min: number, max: number): number {
		return Math.min(max, Math.max(min, value));
	}

	function getContentCoordinatesFromEvent(
		event: MouseEvent,
		{ clampToBounds = false }: { clampToBounds?: boolean } = {}
	): { x: number; y: number; clientX: number; clientY: number } | null {
		if (!pdfContentRef) return null;
		const rect = pdfContentRef.getBoundingClientRect();
		let clientX = event.clientX;
		let clientY = event.clientY;
		if (!clampToBounds) {
			if (clientX < rect.left || clientX > rect.right || clientY < rect.top || clientY > rect.bottom) {
				return null;
			}
		} else {
			clientX = clamp(clientX, rect.left, rect.right);
			clientY = clamp(clientY, rect.top, rect.bottom);
		}
		return { x: clientX - rect.left, y: clientY - rect.top, clientX, clientY };
	}

	function recalculateAbsolutePositions() {
		for (const cut of cuts) {
			if (!cut.absolute_y) {
				const startY = toAbsoluteY(pageHeights, cut.page_number, cut.y);
				const height = cut.height * (pageHeights[cut.page_number - 1] || 0);
				cutStore.updateCut(cut.id, { absolute_y: startY, absolute_height: height });
			}
		}
	}

	// ── Lazy page loading ─────────────────────────────────────────────────
	$effect(() => {
		if (!scrollContainer) return;
		const observer = new IntersectionObserver(
			(entries) => {
				untrack(() => {
					entries.forEach((entry) => {
						if (entry.isIntersecting) {
							const pageNum = parseInt((entry.target as HTMLElement).dataset.page || '0');
							const index = pageNum - 1;
							if (index >= 0 && index < pageImages.length) {
								pagesToLoad.add(index);
								pagesToLoad = new Set(pagesToLoad);
							}
						}
					});
				});
			},
			{ root: null, rootMargin: '500px', threshold: 0 }
		);
		untrack(() => {
			scrollContainer?.querySelectorAll('[data-page]').forEach((el) => observer.observe(el));
		});
		return () => observer.disconnect();
	});

	function onImageLoad(pageNumber: number, img: HTMLImageElement) {
		const index = pageNumber - 1;
		pageHeights[index] = img.getBoundingClientRect().height;
		pageHeights = [...pageHeights];
		loadedPages.add(index);
		loadedPages = new Set(loadedPages);
		if (loadedPages.size === totalPages) recalculateAbsolutePositions();
	}

	// ── Pointer handlers ──────────────────────────────────────────────────
	function handleMouseDown(event: MouseEvent) {
		if (!scrollContainer) return;
		const target = event.target as HTMLElement;
		if (target.tagName === 'BUTTON' || target.closest('button')) return;
		const coords = getContentCoordinatesFromEvent(event);
		if (!coords) return;

		// Non-draw tools: a click on empty canvas just clears the selection.
		if (editor.tool !== 'draw') {
			if (editor.primarySelectedId) editorStore.deselectAll();
			return;
		}

		// Draw tool: begin a selection.
		if (editor.primarySelectedId) editorStore.deselectAll();
		const absoluteY = coords.y;

		if (drawMode === 'continuous') {
			const lastCut = sortedCuts[sortedCuts.length - 1];
			selectionStart = lastCut
				? cutAbsoluteTop(pageHeights, lastCut) + cutAbsoluteHeight(pageHeights, lastCut)
				: 0;
			currentMouseY = absoluteY;
			clickStart = { y: selectionStart, time: Date.now() };
		} else if (drawMode === 'double-click') {
			if (!clickStart) {
				clickStart = { y: absoluteY, time: Date.now() };
				selectionStart = absoluteY;
				currentMouseY = absoluteY;
			} else {
				currentMouseY = absoluteY;
				finishSelection();
				clickStart = null;
			}
		} else {
			selectionStart = absoluteY;
			isSelecting = true;
		}
	}

	function handleMouseMove(event: MouseEvent) {
		if (!scrollContainer) return;
		const clampToBounds = isSelecting || !!clickStart || !!resizeDrag;
		const coords = getContentCoordinatesFromEvent(event, { clampToBounds });
		if (!coords) {
			cursorX = cursorY = cursorClientX = cursorClientY = null;
			return;
		}
		const absoluteY = coords.y;
		cursorX = coords.x;
		cursorY = coords.y;
		cursorClientX = coords.clientX;
		cursorClientY = coords.clientY;

		if (!isSelecting && !clickStart && !resizeDrag) return;

		if (isSelecting && drawMode === 'click-drag') {
			currentMouseY = absoluteY;
			return;
		}
		if ((drawMode === 'double-click' || drawMode === 'continuous') && clickStart) {
			currentMouseY = absoluteY;
			return;
		}
		if (resizeDrag) {
			const delta = absoluteY - resizeDrag.lastMouseY;
			if (resizeDrag.edge === 'top') {
				const newY = resizeDrag.absolute_y + delta;
				const newHeight = resizeDrag.absolute_height - delta;
				if (newHeight > 5 && !checkOverlap(pageHeights, cuts, newY, newY + newHeight, resizeDrag.cutId)) {
					resizeDrag.absolute_y = newY;
					resizeDrag.absolute_height = newHeight;
					resizeDrag.lastMouseY = absoluteY;
				}
			} else {
				const newHeight = resizeDrag.absolute_height + delta;
				if (
					newHeight > 5 &&
					!checkOverlap(pageHeights, cuts, resizeDrag.absolute_y, resizeDrag.absolute_y + newHeight, resizeDrag.cutId)
				) {
					resizeDrag.absolute_height = newHeight;
					resizeDrag.lastMouseY = absoluteY;
				}
			}
		}
	}

	function handleMouseLeave() {
		cursorX = cursorY = cursorClientX = cursorClientY = null;
	}

	function handleMouseUp() {
		if (!scrollContainer) return;
		if (isSelecting && selectionStart !== null && drawMode === 'click-drag') finishSelection();
		if (drawMode === 'continuous' && clickStart) {
			finishSelection();
			clickStart = null;
		}
		if (resizeDrag) saveResizedCut();
	}

	// ── Cut creation / resize ─────────────────────────────────────────────
	async function finishSelection() {
		if (!scrollContainer || selectionStart === null || currentMouseY === null) return;
		const startY = Math.min(selectionStart, currentMouseY);
		const endY = Math.max(selectionStart, currentMouseY);
		const height = endY - startY;
		if (height < 1) {
			selectionStart = currentMouseY = null;
			isSelecting = false;
			return;
		}
		if (checkOverlap(pageHeights, cuts, startY, endY)) {
			toast.warning('Cannot create overlapping sections');
			selectionStart = currentMouseY = null;
			isSelecting = false;
			return;
		}
		const lastCut = sortedCuts[sortedCuts.length - 1];
		const sectionType: 'front' | 'back' = lastCut?.section_type === 'front' ? 'back' : 'front';
		const { page: startPage, relativeY: startRelY } = toPageCoordinates(pageHeights, startY);
		const { page: endPage, relativeY: endRelY } = toPageCoordinates(pageHeights, endY);

		await cutStore.createCut(
			{
				book_id: bookId,
				page_number: startPage,
				x: 0,
				y: startRelY,
				width: 1.0,
				height: endRelY - startRelY + (endPage - startPage),
				absolute_y: startY,
				absolute_height: height,
				section_type: sectionType,
				section_order: cuts.length,
				card_type: 'basic'
			},
			'manual'
		);

		selectionStart = currentMouseY = null;
		isSelecting = false;
	}

	function startResize(cut: Cut, edge: 'top' | 'bottom', event: MouseEvent) {
		event.stopPropagation();
		event.preventDefault();
		const coords = getContentCoordinatesFromEvent(event, { clampToBounds: true });
		if (!coords) return;
		resizeDrag = {
			cutId: cut.id,
			edge,
			absolute_y: cutAbsoluteTop(pageHeights, cut),
			absolute_height: cutAbsoluteHeight(pageHeights, cut),
			lastMouseY: coords.y
		};
	}

	function saveResizedCut() {
		if (!resizeDrag) return;
		const { page: startPage, relativeY: startRelY } = toPageCoordinates(pageHeights, resizeDrag.absolute_y);
		const { page: endPage, relativeY: endRelY } = toPageCoordinates(
			pageHeights,
			resizeDrag.absolute_y + resizeDrag.absolute_height
		);
		cutStore.updateCut(resizeDrag.cutId, {
			page_number: startPage,
			y: startRelY,
			height: endRelY - startRelY + (endPage - startPage),
			absolute_y: resizeDrag.absolute_y,
			absolute_height: resizeDrag.absolute_height
		});
		resizeDrag = null;
	}

	function getCutColor(type: string): string {
		switch (type) {
			case 'front':
				return 'bg-primary/10 border-primary hover:bg-primary/20';
			case 'back':
				return 'bg-success/10 border-success hover:bg-success/20';
			case 'exclude':
				return 'bg-destructive/10 border-destructive/70 hover:bg-destructive/20';
			default:
				return 'bg-muted/10 border-muted-foreground/40';
		}
	}

	function getCutLabel(type: string): string {
		return type === 'front' ? 'Q' : type === 'back' ? 'A' : type === 'exclude' ? '✕' : '?';
	}

	// ── Public API (called by the shell via bind:this) ────────────────────
	export function scrollToCut(cut: Cut) {
		if (!scrollContainer) return;
		const cutY = cutAbsoluteTop(pageHeights, cut);
		scrollContainer.scrollTo({ top: cutY - 100, behavior: 'smooth' });
	}

	export function scrollToPage(pageNumber: number) {
		if (!scrollContainer) return;
		let top = 0;
		for (let i = 0; i < pageNumber - 1; i++) top += pageHeights[i] || 0;
		scrollContainer.scrollTo({ top: Math.max(0, top - 20), behavior: 'smooth' });
	}
</script>

<svelte:window onmousemove={handleMouseMove} onmouseup={handleMouseUp} />

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div
	bind:this={scrollContainer}
	class="h-full overflow-y-auto bg-muted/30"
	onmousedown={handleMouseDown}
	onmouseleave={handleMouseLeave}
	role="application"
	aria-label="PDF page viewer and cut editor"
>
	<div class="mx-auto max-w-4xl px-8 py-10">
		<div
			bind:this={pdfContentRef}
			class="relative overflow-hidden rounded-xl shadow-[0_8px_60px_rgba(0,0,0,0.18)] {editor.tool ===
			'draw'
				? 'cursor-crosshair'
				: ''}"
		>
			<!-- Crosshair (draw tool) -->
			{#if editor.tool === 'draw' && cursorX !== null && cursorY !== null && cursorClientX !== null && cursorClientY !== null}
				<div
					class="pointer-events-none absolute z-50 bg-primary/50"
					style="left: {cursorX}px; top: 0; width: 2px; height: 100%; transform: translateX(-1px);"
				></div>
				<div
					class="pointer-events-none absolute left-0 right-0 z-50 bg-primary/50"
					style="top: {cursorY}px; height: 2px; transform: translateY(-1px);"
				></div>
				<div
					class="pointer-events-none fixed z-50 rounded bg-foreground/90 px-1.5 py-0.5 font-mono text-[10px] text-background shadow"
					style="left: {cursorClientX + 10}px; top: {cursorClientY - 20}px;"
				>
					Y:{Math.round(cursorY)}
				</div>
			{/if}

			<!-- Selection preview -->
			{#if selectionStart !== null && currentMouseY !== null}
				{@const selTop = Math.min(selectionStart, currentMouseY)}
				{@const selHeight = Math.abs(currentMouseY - selectionStart)}
				<div
					class="pointer-events-none absolute left-0 right-0 z-40 border-2 border-dashed border-primary/80 bg-primary/[0.07]"
					style="top: {selTop}px; height: {selHeight}px;"
				></div>
			{/if}

			{#each pageImages as page, index (page.number)}
				{#if pagesToLoad.has(index)}
					<img
						src={page.imageUrl}
						alt="Page {page.number}"
						class="block w-full"
						draggable="false"
						data-page={page.number}
						onload={(e) => onImageLoad(page.number, e.currentTarget as HTMLImageElement)}
					/>
				{:else}
					<div
						class="flex w-full animate-pulse items-center justify-center bg-muted text-xs text-muted-foreground"
						style="height: 1200px;"
						data-page={page.number}
					>
						<span class="font-mono text-[10px] uppercase tracking-widest opacity-50">p{page.number}</span>
					</div>
				{/if}
			{/each}

			<!-- Proposed layer (tool-run ghosts; review/accept arrives with the Run panel) -->
			{#each proposed as p (p.temp_id)}
				<div
					class="pointer-events-none absolute left-0 right-0 z-[6] border-2 border-dashed border-amber-400/80 bg-amber-300/10"
					style="top: {p.absolute_y}px; height: {p.absolute_height}px;"
				>
					<span
						class="absolute left-2 top-1.5 rounded bg-amber-400/90 px-1.5 py-0.5 text-[10px] font-bold text-black/80"
						>proposed</span
					>
				</div>
			{/each}

			<!-- Committed cut overlays -->
			{#each cuts as cut (cut.id)}
				{@const isDragging = resizeDrag?.cutId === cut.id}
				{@const cutY = isDragging ? resizeDrag!.absolute_y : cutAbsoluteTop(pageHeights, cut)}
				{@const cutHeight = isDragging ? resizeDrag!.absolute_height : cutAbsoluteHeight(pageHeights, cut)}
				{@const isSelected = editor.selectedIds.has(cut.id)}
				<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
				<div
					class="group/cut absolute left-0 right-0"
					style="top: {cutY}px; height: {cutHeight}px; z-index: {isSelected ? 10 : 5};"
					role="group"
					onmousedown={(e) => e.stopPropagation()}
				>
					<button
						class="absolute inset-0 border-2 {isDragging ? '' : 'transition-all duration-150'} {getCutColor(
							cut.section_type
						)} {isSelected ? 'ring-2 ring-inset ring-primary/60' : ''}"
						onclick={(e) => {
							e.stopPropagation();
							editorStore.selectCut(cut.id, e.shiftKey);
						}}
						aria-label="Cut {getCutLabel(cut.section_type)}"
					>
						<div class="pointer-events-none absolute left-2 top-1.5 flex select-none items-center gap-1.5">
							<span
								class="inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-bold tracking-wide shadow-sm {cut.section_type ===
								'front'
									? 'bg-primary text-primary-foreground'
									: cut.section_type === 'back'
										? 'bg-success text-success-foreground'
										: 'bg-destructive text-destructive-foreground'}"
							>
								{getCutLabel(cut.section_type)}
							</span>
							{#if cut.label}
								<span
									class="max-w-[120px] truncate rounded bg-black/40 px-1.5 py-0.5 text-[10px] text-white/90 backdrop-blur-sm"
									>{cut.label}</span
								>
							{/if}
						</div>

						<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
						<div
							class="absolute -top-1.5 left-0 right-0 flex h-3 cursor-ns-resize items-center justify-center opacity-0 transition-opacity group-hover/cut:opacity-100"
							onmousedown={(e) => startResize(cut, 'top', e)}
							role="separator"
							aria-label="Resize from top"
						>
							<div class="pointer-events-none flex gap-[3px]">
								<div class="size-[3px] rounded-full bg-current opacity-50"></div>
								<div class="size-[3px] rounded-full bg-current opacity-50"></div>
								<div class="size-[3px] rounded-full bg-current opacity-50"></div>
							</div>
						</div>
						<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
						<div
							class="absolute -bottom-1.5 left-0 right-0 flex h-3 cursor-ns-resize items-center justify-center opacity-0 transition-opacity group-hover/cut:opacity-100"
							onmousedown={(e) => startResize(cut, 'bottom', e)}
							role="separator"
							aria-label="Resize from bottom"
						>
							<div class="pointer-events-none flex gap-[3px]">
								<div class="size-[3px] rounded-full bg-current opacity-50"></div>
								<div class="size-[3px] rounded-full bg-current opacity-50"></div>
								<div class="size-[3px] rounded-full bg-current opacity-50"></div>
							</div>
						</div>
					</button>

					<button
						class="absolute right-1.5 top-1.5 z-10 flex size-5 items-center justify-center rounded-full bg-destructive text-[11px] font-bold text-destructive-foreground opacity-0 shadow-md transition-opacity hover:bg-destructive/90 group-hover/cut:opacity-90"
						onclick={(e) => {
							e.stopPropagation();
							cutStore.deleteCut(cut.id);
						}}
						aria-label="Delete cut"
					>
						×
					</button>
				</div>
			{/each}
		</div>
	</div>
</div>
