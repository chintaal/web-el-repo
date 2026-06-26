<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { on } from 'svelte/events';
	import { untrack } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { cutStore, allCuts } from '$lib/tb/stores/cutStore';
	import { editorStore, type DrawMode } from '$lib/tb/stores/editorStore';
	import { previewStore } from '$lib/tb/stores/previewStore';
	import type { Cut } from '$lib/api/types';
	import type { PageData } from './$types';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import * as Tooltip from '$lib/components/ui/tooltip/index.js';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Settings from '@lucide/svelte/icons/settings';
	import Download from '@lucide/svelte/icons/download';
	import { Spinner } from '$lib/components/ui/spinner/index.js';

	let { data } = $props<{ data: PageData }>();

	let bookId = $state(data.bookId);
	let book = $state(data.book);
	let initialLoading = $state(!data.book);
	let loadError = $state<string | null>(null);
	let exporting = $state(false);
	let showSettings = $state(false);

	onMount(async () => {
		if (data.book) return;
		try {
			const [hydratedBook, hydratedCuts] = await Promise.all([
				apiClient.getBook(bookId),
				apiClient.listCuts(bookId)
			]);
			book = hydratedBook;
			cutStore.initFromData(bookId, hydratedCuts);
			previewStore.init(bookId, hydratedBook.total_pages);
		} catch (e: unknown) {
			loadError = e instanceof Error ? e.message : 'Failed to load book';
			toast.error(loadError);
		} finally {
			initialLoading = false;
		}
	});

	// ── Store initialization & cleanup ────────────────────────────────────
	$effect(() => {
		if (!book) return;
		if (data.book) {
			cutStore.initFromData(bookId, data.cuts);
		}
		previewStore.init(bookId, book.total_pages);
		editorStore.setDrawMode('continuous');
		editorStore.setTool('draw');
		return () => {
			cutStore.flush().then(() => cutStore.reset());
			previewStore.reset();
			editorStore.reset();
		};
	});

	// ── State derived from stores ─────────────────────────────────────────
	let cuts = $derived($allCuts);
	let editor = $derived($editorStore);
	let preview = $derived($previewStore);

	let selectedCut = $derived.by(() => {
		const id = editor.primarySelectedId;
		return id ? cuts.find((c) => c.id === id) ?? null : null;
	});

	let selectionMode = $derived(editor.drawMode);

	// Transient interaction state (continuous-Y specific, stays local).
	let clickStart = $state<{ y: number; time: number } | null>(null);
	let scrollContainer = $state<HTMLDivElement | null>(null);
	let pdfContentRef = $state<HTMLDivElement | null>(null);
	let selectionStart = $state<number | null>(null);
	let currentMouseY = $state<number | null>(null);
	let isSelecting = $state(false);
	let cursorX = $state<number | null>(null);
	let cursorY = $state<number | null>(null);
	let cursorClientX = $state<number | null>(null);
	let cursorClientY = $state<number | null>(null);
	let resizingCut = $state<Cut | null>(null);
	let resizeEdge = $state<'top' | 'bottom' | null>(null);
	let resizeStartY = $state<number>(0);

	// Image descriptors for all pages in document order.
	let pageImages = $derived.by(() => {
		if (!book) return [];
		return Array.from({ length: book.total_pages }, (_, i) => ({
			number: i + 1,
			imageUrl: apiClient.getPageImageURL(bookId, i + 1)
		}));
	});

	// Lazy-load page indexes currently allowed to render as real images.
	let pagesToLoad = $state<Set<number>>(new Set([0, 1, 2, 3, 4]));

	// Observe page placeholders/images and gradually enable image loading.
	$effect(() => {
		if (!scrollContainer) return;
		const observer = new IntersectionObserver(
			(entries) => {
				untrack(() => {
					entries.forEach((entry) => {
						if (entry.isIntersecting) {
							const pageNum = parseInt(
								(entry.target as HTMLElement).dataset.page || '0'
							);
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
			if (scrollContainer) {
				const elements = scrollContainer.querySelectorAll('[data-page]');
				elements.forEach((el) => observer.observe(el));
			}
		});
		return () => observer.disconnect();
	});

	let hasScrolledToStart = $state(false);

	function onImageLoad(pageNumber: number, img: HTMLImageElement) {
		const index = pageNumber - 1;
		previewStore.setPageLoaded(index, img.getBoundingClientRect().height);
		if (preview.loadedPages.size + 1 === book?.total_pages) {
			recalculateAbsolutePositions();
		}
		if (!hasScrolledToStart && data.startPage && pageNumber === data.startPage && scrollContainer) {
			hasScrolledToStart = true;
			setTimeout(() => {
				const el = scrollContainer?.querySelector(`[data-page="${data.startPage}"]`);
				el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
			}, 100);
		}
	}

	// ── Coordinate transforms (continuous-Y specific) ─────────────────────
	function toAbsoluteY(pageNumber: number, relativeY: number): number {
		return previewStore.pageToAbsolute(pageNumber, relativeY);
	}

	function toPageCoordinates(absoluteY: number): { page: number; relativeY: number } {
		const { pageNumber, relativeY } = previewStore.absoluteToPage(absoluteY);
		return { page: pageNumber, relativeY };
	}

	function recalculateAbsolutePositions() {
		const updated = cuts.map((cut) => {
			// Always recompute from authoritative page-relative coordinates
			// so absolute positions stay in sync after all page heights resolve.
			const startY = toAbsoluteY(cut.page_number, cut.y);
			const height = cut.height * (preview.pageHeights[cut.page_number - 1] || 0);
			return { ...cut, absolute_y: startY, absolute_height: height };
		});
		cutStore.setCuts(updated);
	}

	function checkOverlap(startY: number, endY: number, excludeCutId?: number): boolean {
		for (const cut of cuts) {
			if (excludeCutId !== undefined && cut.id === excludeCutId) continue;
			const cutStart = toAbsoluteY(cut.page_number, cut.y);
			const cutEnd = cutStart + cut.height * (preview.pageHeights[cut.page_number - 1] || 0);
			if (startY < cutEnd && endY > cutStart) return true;
		}
		return false;
	}

	let sortedCuts = $derived.by(() => {
		return [...cuts].sort((a, b) => {
			const aY = toAbsoluteY(a.page_number, a.y);
			const bY = toAbsoluteY(b.page_number, b.y);
			return aY - bY;
		});
	});

	let includedCount = $derived(cuts.filter((c) => c.section_type !== 'exclude').length);

	// ── Mouse interaction handlers (continuous-Y specific) ────────────────
	function getContentCoordinatesFromEvent(event: MouseEvent) {
		if (!pdfContentRef) return null;
		const rect = pdfContentRef.getBoundingClientRect();
		// Offset by border so Y=0 aligns with the first page image pixel
		const borderTop = pdfContentRef.clientTop;
		const borderLeft = pdfContentRef.clientLeft;
		return {
			x: event.clientX - rect.left - borderLeft,
			y: event.clientY - rect.top - borderTop,
			clientX: event.clientX,
			clientY: event.clientY
		};
	}

	function handleMouseDown(event: MouseEvent) {
		const target = event.target as HTMLElement;
		if (target.tagName === 'BUTTON' || target.closest('button')) return;

		if (selectedCut) editorStore.deselectAll();

		const coords = getContentCoordinatesFromEvent(event);
		if (!coords) return;
		const absoluteY = coords.y;

		if (selectionMode === 'continuous') {
			const lastCut = sortedCuts[sortedCuts.length - 1];
			if (lastCut) {
				const lastCutY = toAbsoluteY(lastCut.page_number, lastCut.y);
				const lastCutHeight = lastCut.height * (preview.pageHeights[lastCut.page_number - 1] || 0);
				selectionStart = lastCutY + lastCutHeight;
			} else {
				selectionStart = 0;
			}
			currentMouseY = absoluteY;
			clickStart = { y: selectionStart, time: Date.now() };
		} else if (selectionMode === 'double-click') {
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
		const coords = getContentCoordinatesFromEvent(event);
		if (!coords) return;
		const absoluteY = coords.y;

		cursorX = coords.x;
		cursorY = coords.y;
		cursorClientX = coords.clientX;
		cursorClientY = coords.clientY;

		if (!isSelecting && !clickStart && !resizingCut) return;

		if (isSelecting && selectionMode === 'click-drag') {
			currentMouseY = absoluteY;
			return;
		}

		if ((selectionMode === 'double-click' || selectionMode === 'continuous') && clickStart) {
			currentMouseY = absoluteY;
			return;
		}

		if (resizingCut) {
			const delta = absoluteY - resizeStartY;
			const originalY =
				resizingCut.absolute_y || toAbsoluteY(resizingCut.page_number, resizingCut.y);
			const originalHeight =
				resizingCut.absolute_height ||
				resizingCut.height * (preview.pageHeights[resizingCut.page_number - 1] || 0);

			if (resizeEdge === 'top') {
				const newY = originalY + delta;
				const newHeight = originalHeight - delta;
				if (newHeight > 1 && !checkOverlap(newY, newY + newHeight, resizingCut.id)) {
					resizingCut.absolute_y = newY;
					resizingCut.absolute_height = newHeight;
				}
			} else if (resizeEdge === 'bottom') {
				const newHeight = originalHeight + delta;
				if (
					newHeight > 1 &&
					!checkOverlap(originalY, originalY + newHeight, resizingCut.id)
				) {
					resizingCut.absolute_height = newHeight;
				}
			}
			resizeStartY = absoluteY;
		}
	}

	function handleMouseLeave() {
		cursorX = null;
		cursorY = null;
		cursorClientX = null;
		cursorClientY = null;
	}

	function handleMouseUp() {
		if (isSelecting && selectionStart !== null && selectionMode === 'click-drag') {
			finishSelection();
		}
		if (selectionMode === 'continuous' && clickStart) {
			finishSelection();
			clickStart = null;
		}
		if (resizingCut) saveResizedCut();
	}

	// ── Cut CRUD (delegates to cutStore) ──────────────────────────────────
	async function finishSelection() {
		if (selectionStart === null || currentMouseY === null) return;

		const startY = Math.min(selectionStart, currentMouseY);
		const endY = Math.max(selectionStart, currentMouseY);
		const height = endY - startY;

		if (height < 1) {
			selectionStart = null;
			currentMouseY = null;
			isSelecting = false;
			return;
		}

		if (checkOverlap(startY, endY)) {
			toast.warning('Cannot create overlapping sections');
			selectionStart = null;
			currentMouseY = null;
			isSelecting = false;
			return;
		}

		const { page: startPage, relativeY: startRelY } = toPageCoordinates(startY);
		const { page: endPage, relativeY: endRelY } = toPageCoordinates(endY);

		await cutStore.createCut({
			book_id: bookId,
			page_number: startPage,
			x: 0,
			y: startRelY,
			width: 1.0,
			height: endRelY - startRelY + (endPage - startPage),
			absolute_y: startY,
			absolute_height: height,
			section_type: 'front' as const,
			section_order: cuts.length,
			card_type: 'basic'
		}, 'pdf-cutter');

		selectionStart = null;
		currentMouseY = null;
		isSelecting = false;
	}

	function startResize(cut: Cut, edge: 'top' | 'bottom', event: MouseEvent) {
		event.stopPropagation();
		const coords = getContentCoordinatesFromEvent(event);
		if (!coords) return;
		resizingCut = { ...cut };
		resizeEdge = edge;
		resizeStartY = coords.y;
	}

	async function saveResizedCut() {
		if (!resizingCut) return;
		const { page: startPage, relativeY: startRelY } = toPageCoordinates(resizingCut.absolute_y!);
		const { page: endPage, relativeY: endRelY } = toPageCoordinates(
			resizingCut.absolute_y! + resizingCut.absolute_height!
		);

		cutStore.updateCut(resizingCut.id, {
			page_number: startPage,
			y: startRelY,
			height: endRelY - startRelY + (endPage - startPage),
			absolute_y: resizingCut.absolute_y,
			absolute_height: resizingCut.absolute_height
		});

		resizingCut = null;
		resizeEdge = null;
	}

	function updateCutType(cut: Cut, type: 'front' | 'exclude') {
		cutStore.updateCut(cut.id, { section_type: type });
	}

	async function handleDeleteCut(cutId: number) {
		const ok = await cutStore.deleteCut(cutId);
		if (!ok) toast.error('Failed to delete section');
		if (editor.primarySelectedId === cutId) editorStore.deselectAll();
	}

	async function clearAllCuts() {
		if (!confirm(`Delete all ${cuts.length} cuts?`)) return;
		const ok = await cutStore.deleteAllCuts();
		if (ok) {
			editorStore.deselectAll();
			toast.success('All sections cleared');
		} else {
			toast.error('Failed to clear sections');
		}
	}

	async function exportAsZip() {
		if (!book) return;
		exporting = true;
		try {
			const blob = await apiClient.exportCutsAsZip(bookId);
			const url = window.URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${book.title}_cuts.zip`;
			a.click();
			window.URL.revokeObjectURL(url);
		} catch {
			toast.error('Failed to export ZIP');
		} finally {
			exporting = false;
		}
	}

	function getCutColor(type: string): string {
		return type === 'exclude'
			? 'bg-muted-foreground/20 border-muted-foreground hover:bg-muted-foreground/30'
			: 'bg-primary/20 border-primary hover:bg-primary/30';
	}

	function getCutLabel(type: string): string {
		return type === 'exclude' ? 'Excluded' : 'Include';
	}

	function setSelectionMode(mode: DrawMode) {
		editorStore.setDrawMode(mode);
	}

	// ── Keyboard shortcuts ────────────────────────────────────────────────
	$effect(() => {
		const off = on(document, 'keydown', (e: KeyboardEvent) => {
			const tag = (e.target as HTMLElement)?.tagName;
			if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

			if (e.key === 'Escape') {
				editorStore.deselectAll();
			}

			if (!selectedCut) return;

			if (e.key === 'Delete' || e.key === 'Backspace') {
				e.preventDefault();
				handleDeleteCut(selectedCut.id);
			}
			if (e.key === 'e' || e.key === 'E') {
				updateCutType(selectedCut, 'exclude');
			}
			if (e.key === 'i' || e.key === 'I') {
				updateCutType(selectedCut, 'front');
			}
			if ((e.metaKey || e.ctrlKey) && e.key === 'z' && !e.shiftKey) {
				e.preventDefault();
				cutStore.undo();
			}
			if ((e.metaKey || e.ctrlKey) && e.key === 'z' && e.shiftKey) {
				e.preventDefault();
				cutStore.redo();
			}
		});
		return off;
	});
</script>

<svelte:window onmousemove={handleMouseMove} onmouseup={handleMouseUp} />

{#if initialLoading}
	<main class="flex min-h-svh items-center justify-center">
		<div class="flex flex-col items-center gap-3 text-muted-foreground">
			<Spinner class="size-8" />
			<p>Loading PDF cutter...</p>
		</div>
	</main>
{:else if !book}
	<main class="flex min-h-svh items-center justify-center px-6">
		<div class="max-w-md text-center">
			<p class="text-lg font-medium text-foreground">Could not load this book</p>
			<p class="mt-2 text-sm text-muted-foreground">
				{loadError ?? 'The book may not exist or you may not have access.'}
			</p>
			<Button class="mt-6" variant="outline" onclick={() => goto('/')}>Back to library</Button>
		</div>
	</main>
{:else}
	<!-- Sticky top bar -->
	<header class="fixed left-0 right-0 top-0 z-50 border-b bg-background/95 backdrop-blur supports-backdrop-filter:bg-background/60">
		<div class="mx-auto flex max-w-7xl items-center justify-between px-8 py-4">
			<div class="flex items-center gap-4">
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="ghost" size="sm" class="gap-2" onclick={() => goto(`/tb/books/${bookId}`)}>
							<ArrowLeft class="size-5" />
							Home
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Back to book</Tooltip.Content>
				</Tooltip.Root>
				<div class="h-8 w-px bg-border"></div>
				<div>
					<div class="flex items-center gap-2">
						<Badge variant="secondary" class="uppercase tracking-wider">PDF Cutter</Badge>
						<h1 class="text-lg font-bold tracking-tight">{book.title}</h1>
					</div>
					<p class="text-sm text-muted-foreground">
						{book.total_pages} pages · {cuts.length} cuts · {includedCount} included
					</p>
				</div>
			</div>
			<div class="flex items-center gap-3">
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="outline" size="icon" onclick={() => (showSettings = true)} aria-label="Settings">
							<Settings class="size-5" />
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Settings</Tooltip.Content>
				</Tooltip.Root>
				<Button variant="outline" size="sm" class="text-destructive hover:text-destructive" onclick={clearAllCuts} disabled={cuts.length === 0}>
					Clear All
				</Button>
				<Button onclick={exportAsZip} disabled={exporting || includedCount === 0}>
					{#if exporting}
						Exporting...
					{:else}
						<Download class="size-4" />
						Export ZIP ({includedCount})
					{/if}
				</Button>
			</div>
		</div>
	</header>

	<!-- Two-pane workspace: continuous document on left, selected-cut sidebar on right -->
	<div class="flex h-screen pt-20 bg-muted/30">
		<!-- Continuous PDF Scroll -->
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<div
			bind:this={scrollContainer}
			class="flex-1 overflow-y-auto scrollbar-thin scrollbar-thumb-muted-foreground/30 scrollbar-track-transparent"
			style="cursor: crosshair;"
			onmousedown={handleMouseDown}
			onmouseleave={handleMouseLeave}
			role="application"
			aria-label="PDF page viewer and section selector"
		>
			<div class="max-w-4xl mx-auto py-8">
				<div bind:this={pdfContentRef} class="relative bg-card shadow-lg border rounded-lg overflow-hidden">
					<!-- Crosshair guides -->
					{#if cursorX !== null && cursorY !== null && cursorClientX !== null && cursorClientY !== null}
						{@const absoluteY = cursorY}
						<div
							class="absolute pointer-events-none z-50 bg-primary/50"
							style="left: {cursorX}px; top: 0; width: 2px; height: 100%;"
						></div>
						<div
							class="absolute pointer-events-none z-50 bg-primary/50 left-0 right-0"
							style="top: {absoluteY}px; height: 2px;"
						></div>
						<div
							class="fixed pointer-events-none z-50 bg-foreground/90 text-background text-xs px-2 py-1 rounded shadow-lg font-mono"
							style="left: {cursorClientX + 12}px; top: {cursorClientY - 24}px;"
						>
							Y: {Math.round(absoluteY)}px
						</div>
					{/if}

					<!-- Page stream -->
					{#each pageImages as page, index (page.number)}
						{#if pagesToLoad.has(index)}
							<img
								src={page.imageUrl}
								alt="Page {page.number}"
								class="w-full block"
								draggable="false"
								data-page={page.number}
								onload={(e) =>
									onImageLoad(page.number, e.currentTarget as HTMLImageElement)}
							/>
						{:else}
							<div
								class="w-full bg-muted flex items-center justify-center text-muted-foreground"
								style="height: 1200px;"
								data-page={page.number}
							>
								Page {page.number}
							</div>
						{/if}
					{/each}

					<!-- Cut overlays positioned in absolute continuous Y space -->
					{#each cuts as cut (cut.id)}
						{@const isBeingResized = resizingCut !== null && resizingCut.id === cut.id}
						{@const cutY = isBeingResized
							? (resizingCut!.absolute_y ?? toAbsoluteY(cut.page_number, cut.y))
							: toAbsoluteY(cut.page_number, cut.y)}
						{@const cutHeight = isBeingResized
							? (resizingCut!.absolute_height ?? cut.height * (preview.pageHeights[cut.page_number - 1] || 0))
							: cut.height * (preview.pageHeights[cut.page_number - 1] || 0)}

						<button
							class="absolute left-0 right-0 border-2 transition-all duration-200 group/cut {getCutColor(
								cut.section_type
							)} {editor.primarySelectedId === cut.id
								? 'ring-4 ring-offset-2 ring-primary z-10'
								: ''}"
							style="top: {cutY}px; height: {cutHeight}px;"
							onclick={(e) => {
								e.stopPropagation();
								editorStore.selectCut(cut.id);
							}}
						>
							<div
								class="absolute left-4 top-4 text-sm font-bold uppercase tracking-wider opacity-80 bg-card/90 px-2 py-1 rounded"
							>
								{getCutLabel(cut.section_type)}
							</div>

							<!-- Resize handles -->
							<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
							<div
								class="absolute left-0 right-0 h-2 -top-1 cursor-ns-resize hover:bg-primary/50 opacity-0 group-hover/cut:opacity-100 transition-opacity"
								onmousedown={(e) => startResize(cut, 'top', e)}
								role="separator"
								aria-label="Resize section from top"
							></div>
							<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
							<div
								class="absolute left-0 right-0 h-2 -bottom-1 cursor-ns-resize hover:bg-primary/50 opacity-0 group-hover/cut:opacity-100 transition-opacity"
								onmousedown={(e) => startResize(cut, 'bottom', e)}
								role="separator"
								aria-label="Resize section from bottom"
							></div>
						</button>
						<!-- Floating quick-delete -->
						<button
							class="absolute -right-4 w-8 h-8 bg-destructive hover:bg-destructive/90 text-white rounded-full shadow-xl opacity-0 group-hover/cut:opacity-100 transition-all duration-200 flex items-center justify-center font-bold z-20 pointer-events-auto"
							style="top: {cutY + cutHeight / 2 - 16}px;"
							onclick={(e) => {
								e.stopPropagation();
								handleDeleteCut(cut.id);
							}}
						>
							&times;
						</button>
					{/each}

					<!-- Active selection overlay -->
					{#if selectionStart !== null && currentMouseY !== null}
						{@const selStartY = Math.min(selectionStart, currentMouseY)}
						{@const selHeight = Math.abs(currentMouseY - selectionStart)}
						{@const hasOverlap = checkOverlap(selStartY, selStartY + selHeight)}

						<div
							class="absolute left-0 right-0 border-2 border-dashed pointer-events-none z-30 {hasOverlap
								? 'bg-destructive/20 border-destructive'
								: 'bg-primary/20 border-primary'}"
							style="top: {selStartY}px; height: {selHeight}px;"
						>
							<div
								class="absolute left-4 top-4 text-sm font-bold bg-card/90 px-2 py-1 rounded {hasOverlap
									? 'text-destructive'
									: 'text-primary'}"
							>
								{hasOverlap ? 'Overlaps!' : 'New Cut'}
							</div>
						</div>
					{/if}
				</div>

				<!-- Instructions -->
				<div class="mt-8 p-6 bg-card rounded-xl shadow-md border border-border">
					<h3 class="font-bold text-foreground mb-2">How to use PDF Cutter:</h3>
					<ul class="text-sm text-muted-foreground space-y-1">
						{#if selectionMode === 'click-drag'}
							<li>Click and drag to select a region</li>
							<li>Release to create a cut</li>
						{:else if selectionMode === 'double-click'}
							<li>Click once to set the start point</li>
							<li>Click again to set the end point</li>
						{:else}
							<li>Click to start from the last cut (or top of document)</li>
							<li>Drag to your end point and release</li>
						{/if}
						<li>Click a cut to toggle between <strong>Include</strong> and <strong>Exclude</strong></li>
						<li>Hover and drag edges to resize cuts</li>
						<li>Press <strong>Ctrl+Z</strong> to undo, <strong>Ctrl+Shift+Z</strong> to redo</li>
						<li>Click <strong>Export ZIP</strong> to download all included cuts as images</li>
					</ul>
				</div>
			</div>
		</div>

		<!-- Sidebar shown only when a cut is selected -->
		{#if selectedCut}
			<div
				class="w-[380px] border-l border-border bg-card backdrop-blur-xl overflow-y-auto shadow-2xl"
			>
				<div
					class="sticky top-0 bg-card/95 backdrop-blur-xl border-b border-border p-8 z-10"
				>
					<div class="flex items-center justify-between mb-6">
						<h2 class="text-xl font-bold text-foreground">Edit Cut</h2>
						<button
							onclick={() => editorStore.deselectAll()}
							class="p-2.5 hover:bg-muted rounded-xl transition-all duration-200"
							aria-label="Close sidebar"
						>
							<svg
								class="w-5 h-5"
								fill="none"
								stroke="currentColor"
								viewBox="0 0 24 24"
							>
								<path
									stroke-linecap="round"
									stroke-linejoin="round"
									stroke-width="2"
									d="M6 18L18 6M6 6l12 12"
								/>
							</svg>
						</button>
					</div>

					<!-- Type selector -->
					<div class="space-y-3">
						<div class="text-sm font-bold text-foreground uppercase tracking-wide">
							Export Status
						</div>
						<div class="grid grid-cols-2 gap-3">
							<button
								onclick={() => selectedCut && updateCutType(selectedCut, 'front')}
								class="px-4 py-3 text-sm font-bold rounded-xl border-2 transition-all duration-200 {selectedCut.section_type !== 'exclude'
									? 'border-primary bg-primary/10 text-primary shadow-lg shadow-primary/20'
									: 'border-border hover:border-muted-foreground/30 hover:bg-muted'}"
							>
								Include
							</button>
							<button
								onclick={() =>
									selectedCut && updateCutType(selectedCut, 'exclude')}
								class="px-4 py-3 text-sm font-bold rounded-xl border-2 transition-all duration-200 {selectedCut.section_type === 'exclude'
									? 'border-muted-foreground bg-muted text-muted-foreground shadow-lg shadow-muted-foreground/20'
									: 'border-border hover:border-muted-foreground/30 hover:bg-muted'}"
							>
								Exclude
							</button>
						</div>
					</div>
				</div>

				<div class="p-8">
					{#if selectedCut.section_type !== 'exclude'}
						<div class="space-y-4">
							<div class="text-sm font-bold text-foreground uppercase tracking-wide">
								Preview
							</div>
							<div class="bg-muted rounded-xl p-4 border border-border">
								<img
									src={apiClient.getCutImageURL(bookId, selectedCut.id)}
									alt="Cut preview"
									class="w-full rounded-lg shadow-sm"
								/>
							</div>
							<div class="text-xs text-muted-foreground">
								Page {selectedCut.page_number} · This cut will be included in the
								ZIP export
							</div>
						</div>
					{:else}
						<div class="bg-linear-to-br from-muted to-muted/80 rounded-2xl p-8 text-center">
							<div
								class="w-16 h-16 mx-auto mb-4 bg-muted-foreground/20 rounded-full flex items-center justify-center"
							>
								<svg
									class="w-8 h-8 text-muted-foreground"
									fill="none"
									stroke="currentColor"
									viewBox="0 0 24 24"
								>
									<path
										stroke-linecap="round"
										stroke-linejoin="round"
										stroke-width="2"
										d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636"
									/>
								</svg>
							</div>
							<p class="text-foreground font-bold text-lg mb-1">Cut Excluded</p>
							<p class="text-sm text-muted-foreground">
								This won't be included in the ZIP export
							</p>
						</div>
					{/if}

					<button
						onclick={() => selectedCut && handleDeleteCut(selectedCut.id)}
						class="w-full mt-6 px-6 py-3 text-sm font-semibold text-destructive border-2 border-destructive/20 hover:bg-destructive/5 hover:border-destructive/30 rounded-xl transition-all duration-200"
					>
						Delete Cut
					</button>
				</div>
			</div>
		{/if}
	</div>

<Dialog.Root bind:open={showSettings}>
	<Dialog.Content class="max-w-md sm:max-w-md" showCloseButton>
		<Dialog.Header>
			<Dialog.Title>Settings</Dialog.Title>
			<Dialog.Description>Customize your workflow</Dialog.Description>
		</Dialog.Header>
		<div class="space-y-6 py-4">
				<div>
					<h3 class="text-sm font-bold text-foreground uppercase tracking-wide mb-3">
						Selection Mode
					</h3>
					<div class="space-y-3">
						<button
							onclick={() => setSelectionMode('click-drag')}
							class="w-full p-4 rounded-xl border-2 transition-all duration-200 text-left {selectionMode ===
							'click-drag'
								? 'border-primary bg-primary/10'
								: 'border-border hover:border-muted-foreground/30 hover:bg-muted'}"
						>
							<div class="flex items-start gap-3">
								<div
									class="w-5 h-5 mt-0.5 rounded-full border-2 flex items-center justify-center {selectionMode ===
									'click-drag'
										? 'border-primary bg-primary'
										: 'border-muted-foreground/40'}"
								>
									{#if selectionMode === 'click-drag'}
										<div class="w-2 h-2 bg-white rounded-full"></div>
									{/if}
								</div>
								<div class="flex-1">
									<div class="font-bold text-foreground mb-1">Click & Drag</div>
									<div class="text-sm text-muted-foreground">
										Click and hold, then drag to select a region.
									</div>
								</div>
							</div>
						</button>

						<button
							onclick={() => setSelectionMode('double-click')}
							class="w-full p-4 rounded-xl border-2 transition-all duration-200 text-left {selectionMode ===
							'double-click'
								? 'border-primary bg-primary/10'
								: 'border-border hover:border-muted-foreground/30 hover:bg-muted'}"
						>
							<div class="flex items-start gap-3">
								<div
									class="w-5 h-5 mt-0.5 rounded-full border-2 flex items-center justify-center {selectionMode ===
									'double-click'
										? 'border-primary bg-primary'
										: 'border-muted-foreground/40'}"
								>
									{#if selectionMode === 'double-click'}
										<div class="w-2 h-2 bg-white rounded-full"></div>
									{/if}
								</div>
								<div class="flex-1">
									<div class="font-bold text-foreground mb-1">Double Click</div>
									<div class="text-sm text-muted-foreground">
										Click once to set start, click again to set end.
									</div>
								</div>
							</div>
						</button>

						<button
							onclick={() => setSelectionMode('continuous')}
							class="w-full p-4 rounded-xl border-2 transition-all duration-200 text-left {selectionMode ===
							'continuous'
								? 'border-primary bg-primary/10'
								: 'border-border hover:border-muted-foreground/30 hover:bg-muted'}"
						>
							<div class="flex items-start gap-3">
								<div
									class="w-5 h-5 mt-0.5 rounded-full border-2 flex items-center justify-center {selectionMode ===
									'continuous'
										? 'border-primary bg-primary'
										: 'border-muted-foreground/40'}"
								>
									{#if selectionMode === 'continuous'}
										<div class="w-2 h-2 bg-white rounded-full"></div>
									{/if}
								</div>
								<div class="flex-1">
									<div class="font-bold text-foreground mb-1">Continuous</div>
									<div class="text-sm text-muted-foreground">
										Auto-starts from last cut. No gaps between cuts.
									</div>
								</div>
							</div>
						</button>
					</div>
				</div>
		</div>
		<Dialog.Footer>
			<Button onclick={() => (showSettings = false)}>Done</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>
{/if}
