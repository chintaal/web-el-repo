<script lang="ts">
	/**
	 * /ankify — Professional flashcard authoring workspace.
	 *
	 * 3-panel layout: CutsNavigator (left) | PDF continuous scroll (center) | CutEditor + Preview (right).
	 * Selections in absolute Y coordinates, cuts span page boundaries.
	 * Wired to cutStore for undo/redo + debounced saves.
	 */
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { untrack } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { cutStore, allCuts } from '$lib/tb/stores/cutStore';
	import { editorStore } from '$lib/tb/stores/editorStore';
	import type { Cut } from '$lib/api/types';
	import type { PageData } from './$types';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import * as Tooltip from '$lib/components/ui/tooltip/index.js';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Settings from '@lucide/svelte/icons/settings';
	import Eye from '@lucide/svelte/icons/eye';
	import Download from '@lucide/svelte/icons/download';
	import PanelLeftClose from '@lucide/svelte/icons/panel-left-close';
	import PanelRightClose from '@lucide/svelte/icons/panel-right-close';
	import PanelLeftOpen from '@lucide/svelte/icons/panel-left-open';
	import PanelRightOpen from '@lucide/svelte/icons/panel-right-open';
	import CommandIcon from '@lucide/svelte/icons/command';
	import CutsNavigator from '$lib/tb/components/ankify/CutsNavigator.svelte';
	import CutEditor from '$lib/tb/components/ankify/CutEditor.svelte';
	import LiveCardPreview from '$lib/tb/components/ankify/LiveCardPreview.svelte';
	import CommandPalette from '$lib/tb/components/ankify/CommandPalette.svelte';
	import { createShortcutRegistry } from '$lib/tb/components/ankify/shortcutRegistry';
	import { pairCutsIntoCards } from '$lib/tb/utils/cut-pairing';

	let { data } = $props<{ data: PageData }>();

	// ── Store initialization & cleanup ────────────────────────────────────

	let bookId = $state(data.bookId);
	let book = $state(data.book);
	let initialLoading = $state(!data.book);

	onMount(async () => {
		if (!data.book) {
			try {
				const [hydratedBook, hydratedCuts] = await Promise.all([
					apiClient.getBook(bookId),
					apiClient.listCuts(bookId)
				]);
				book = hydratedBook as any;
				cutStore.initFromData(bookId, hydratedCuts);
			} catch (e: unknown) {
				toast.error(e instanceof Error ? e.message : 'Failed to load book');
			} finally {
				initialLoading = false;
			}
		}
	});

	$effect(() => {
		cutStore.initFromData(bookId, data.cuts);
		editorStore.setTool('select');
		return () => {
			cutStore.flush().then(() => cutStore.reset());
			editorStore.reset();
		};
	});

	// ── State from stores ─────────────────────────────────────────────────

	let cuts = $derived($allCuts);
	let editor = $derived($editorStore);

	let selectedCut = $derived.by(() => {
		const id = editor.primarySelectedId;
		return id ? cuts.find((c) => c.id === id) ?? null : null;
	});

	let pairedCards = $derived.by(() => pairCutsIntoCards(cuts));

	// Find paired back cut for the selected front cut (for LiveCardPreview)
	let pairedCut = $derived.by(() => {
		if (!selectedCut || selectedCut.section_type !== 'front') return null;
		const card = pairedCards.find((entry) => entry.front.some((cut) => cut.id === selectedCut.id));
		return card?.back?.[0] ?? null;
	});

	// ── UI state ──────────────────────────────────────────────────────────

	let generating = $state(false);
	let showPreview = $state(false);
	let showSettings = $state(false);
	let showCommandPalette = $state(false);
	let leftPanelOpen = $state(
		typeof localStorage !== 'undefined'
			? localStorage.getItem('ankify-left-panel') !== 'closed'
			: true
	);
	let rightPanelOpen = $state(
		typeof localStorage !== 'undefined'
			? localStorage.getItem('ankify-right-panel') !== 'closed'
			: true
	);

	function toggleLeftPanel() {
		leftPanelOpen = !leftPanelOpen;
		localStorage.setItem('ankify-left-panel', leftPanelOpen ? 'open' : 'closed');
	}

	function toggleRightPanel() {
		rightPanelOpen = !rightPanelOpen;
		localStorage.setItem('ankify-right-panel', rightPanelOpen ? 'open' : 'closed');
	}

	// ── Selection mode ────────────────────────────────────────────────────

	let selectionMode = $state<'click-drag' | 'double-click' | 'continuous'>('click-drag');
	let clickStart = $state<{ y: number; time: number } | null>(null);

	// ── Continuous scroll state ───────────────────────────────────────────

	let scrollContainer = $state<HTMLDivElement | null>(null);
	let pdfContentRef = $state<HTMLDivElement | null>(null);
	let pageHeights = $state<number[]>([]);
	let pagesToLoad = $state<Set<number>>(new Set([0, 1, 2, 3, 4]));
	let selectionStart = $state<number | null>(null);
	let currentMouseY = $state<number | null>(null);
	let isSelecting = $state(false);
	let cursorX = $state<number | null>(null);
	let cursorY = $state<number | null>(null);
	let cursorClientX = $state<number | null>(null);
	let cursorClientY = $state<number | null>(null);
	/**
	 * Live resize drag state — read by the template to position the overlay
	 * during drag without touching the store on every pixel.
	 */
	let resizeDrag = $state<{
		cutId: number;
		edge: 'top' | 'bottom';
		absolute_y: number;
		absolute_height: number;
		lastMouseY: number;
	} | null>(null);
	let loadedPages = $state<Set<number>>(new Set());

	let pageImages = $derived.by(() => {
		if (!book) return [];
		return Array.from({ length: book.total_pages }, (_, i) => ({
			number: i + 1,
			imageUrl: apiClient.getPageImageURL(bookId, i + 1)
		}));
	});

	function clamp(value: number, min: number, max: number): number {
		return Math.min(max, Math.max(min, value));
	}

	// All pointer math is anchored to the actual PDF content box so overlays stay aligned.
	function getContentCoordinatesFromEvent(
		event: MouseEvent,
		{ clampToBounds = false }: { clampToBounds?: boolean } = {}
	): { x: number; y: number; clientX: number; clientY: number } | null {
		if (!pdfContentRef) return null;
		const rect = pdfContentRef.getBoundingClientRect();
		let clientX = event.clientX;
		let clientY = event.clientY;

		if (!clampToBounds) {
			if (
				clientX < rect.left ||
				clientX > rect.right ||
				clientY < rect.top ||
				clientY > rect.bottom
			) {
				return null;
			}
		} else {
			clientX = clamp(clientX, rect.left, rect.right);
			clientY = clamp(clientY, rect.top, rect.bottom);
		}

		return {
			x: clientX - rect.left,
			y: clientY - rect.top,
			clientX,
			clientY
		};
	}

	// ── Coordinate helpers ────────────────────────────────────────────────

	function toAbsoluteY(pageNumber: number, relativeY: number): number {
		let absoluteY = 0;
		for (let i = 0; i < pageNumber - 1; i++) {
			absoluteY += pageHeights[i] || 0;
		}
		return absoluteY + relativeY * (pageHeights[pageNumber - 1] || 0);
	}

	function toPageCoordinates(absoluteY: number): { page: number; relativeY: number } {
		let accumulated = 0;
		for (let i = 0; i < pageHeights.length; i++) {
			const pageHeight = pageHeights[i] || 0;
			if (accumulated + pageHeight > absoluteY) {
				return { page: i + 1, relativeY: (absoluteY - accumulated) / pageHeight };
			}
			accumulated += pageHeight;
		}
		return { page: pageHeights.length, relativeY: 1 };
	}

	function recalculateAbsolutePositions() {
		const updated = cuts.map((cut) => {
			if (!cut.absolute_y) {
				const startY = toAbsoluteY(cut.page_number, cut.y);
				const height = cut.height * (pageHeights[cut.page_number - 1] || 0);
				cutStore.updateCut(cut.id, { absolute_y: startY, absolute_height: height });
			}
			return cut;
		});
	}

	function checkOverlap(startY: number, endY: number, excludeCutId?: number): boolean {
		for (const cut of cuts) {
			if (excludeCutId !== undefined && cut.id === excludeCutId) continue;
			const cutStart = cut.absolute_y || toAbsoluteY(cut.page_number, cut.y);
			const cutEnd =
				cutStart + (cut.absolute_height || cut.height * (pageHeights[cut.page_number - 1] || 0));
			if (startY < cutEnd && endY > cutStart) return true;
		}
		return false;
	}

	// ── Lazy loading ──────────────────────────────────────────────────────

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
		loadedPages.add(index);
		loadedPages = new Set(loadedPages);
		if (loadedPages.size === book?.total_pages) {
			recalculateAbsolutePositions();
		}
	}

	// ── Card preview logic ────────────────────────────────────────────────

	async function stitchImagesVertically(imageUrls: string[]): Promise<string> {
		if (imageUrls.length === 0) return '';
		if (imageUrls.length === 1) return imageUrls[0];
		const canvas = document.createElement('canvas');
		const ctx = canvas.getContext('2d');
		if (!ctx) return imageUrls[0];
		const images = await Promise.all(
			imageUrls.map(
				(url) =>
					new Promise<HTMLImageElement>((resolve, reject) => {
						const img = new Image();
						img.crossOrigin = 'anonymous';
						img.onload = () => resolve(img);
						img.onerror = reject;
						img.src = url;
					})
			)
		);
		const totalH = images.reduce((sum, img) => sum + img.height, 0);
		canvas.width = Math.max(...images.map((img) => img.width));
		canvas.height = totalH;
		let yOffset = 0;
		for (const img of images) {
			ctx.drawImage(img, 0, yOffset);
			yOffset += img.height;
		}
		return canvas.toDataURL('image/png');
	}

	interface Card {
		number: number;
		front: Cut[];
		back: Cut[];
		frontImageUrl?: string;
		backImageUrl?: string;
	}

	let previewCards = $derived.by(() => {
		return pairedCards.map((card, index): Card => ({
			number: index + 1,
			front: card.front,
			back: card.back,
			frontImageUrl: undefined,
			backImageUrl: undefined
		}));
	});

	$effect(() => {
		if (showPreview) {
			previewCards.forEach(async (card) => {
				if (card.front.length > 0 && !card.frontImageUrl) {
					const urls = card.front.map((cut) => apiClient.getCutImageURL(bookId, cut.id));
					card.frontImageUrl = await stitchImagesVertically(urls);
				}
				if (card.back.length > 0 && !card.backImageUrl) {
					const urls = card.back.map((cut) => apiClient.getCutImageURL(bookId, cut.id));
					card.backImageUrl = await stitchImagesVertically(urls);
				}
			});
		}
	});

	let sortedCuts = $derived.by(() => {
		return [...cuts].sort((a, b) => {
			const aY = a.absolute_y || toAbsoluteY(a.page_number, a.y);
			const bY = b.absolute_y || toAbsoluteY(b.page_number, b.y);
			return aY - bY;
		});
	});

	// ── Mouse handlers ────────────────────────────────────────────────────

	function handleMouseDown(event: MouseEvent) {
		if (!scrollContainer) return;
		const target = event.target as HTMLElement;
		if (target.tagName === 'BUTTON' || target.closest('button')) return;
		const coords = getContentCoordinatesFromEvent(event);
		if (!coords) return;

		// Deselect on canvas click
		if (editor.primarySelectedId) editorStore.deselectAll();
		const absoluteY = coords.y;

		if (selectionMode === 'continuous') {
			const lastCut = sortedCuts[sortedCuts.length - 1];
			if (lastCut) {
				const lastCutY = lastCut.absolute_y || toAbsoluteY(lastCut.page_number, lastCut.y);
				const lastCutHeight =
					lastCut.absolute_height || lastCut.height * (pageHeights[lastCut.page_number - 1] || 0);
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
		if (!scrollContainer) return;
		const clampToBounds = isSelecting || !!clickStart || !!resizeDrag;
		const coords = getContentCoordinatesFromEvent(event, { clampToBounds });
		if (!coords) {
			cursorX = null;
			cursorY = null;
			cursorClientX = null;
			cursorClientY = null;
			return;
		}

		const absoluteY = coords.y;
		cursorX = coords.x;
		cursorY = coords.y;
		cursorClientX = coords.clientX;
		cursorClientY = coords.clientY;

		if (!isSelecting && !clickStart && !resizeDrag) return;

		if (isSelecting && selectionMode === 'click-drag') {
			currentMouseY = absoluteY;
			return;
		}
		if ((selectionMode === 'double-click' || selectionMode === 'continuous') && clickStart) {
			currentMouseY = absoluteY;
			return;
		}
		if (resizeDrag) {
			const delta = absoluteY - resizeDrag.lastMouseY;
			if (resizeDrag.edge === 'top') {
				const newY = resizeDrag.absolute_y + delta;
				const newHeight = resizeDrag.absolute_height - delta;
				if (newHeight > 5 && !checkOverlap(newY, newY + newHeight, resizeDrag.cutId)) {
					resizeDrag.absolute_y = newY;
					resizeDrag.absolute_height = newHeight;
					resizeDrag.lastMouseY = absoluteY;
				}
			} else {
				const newHeight = resizeDrag.absolute_height + delta;
				if (newHeight > 5 && !checkOverlap(resizeDrag.absolute_y, resizeDrag.absolute_y + newHeight, resizeDrag.cutId)) {
					resizeDrag.absolute_height = newHeight;
					resizeDrag.lastMouseY = absoluteY;
				}
			}
		}
	}

	function handleMouseLeave() {
		cursorX = null;
		cursorY = null;
		cursorClientX = null;
		cursorClientY = null;
	}

	function handleMouseUp() {
		if (!scrollContainer) return;
		if (isSelecting && selectionStart !== null && selectionMode === 'click-drag') finishSelection();
		if (selectionMode === 'continuous' && clickStart) {
			finishSelection();
			clickStart = null;
		}
		if (resizeDrag) saveResizedCut();
	}

	// ── Cut creation ──────────────────────────────────────────────────────

	async function finishSelection() {
		if (!scrollContainer || selectionStart === null || currentMouseY === null) return;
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
		const lastCut = sortedCuts[sortedCuts.length - 1];
		const sectionType: 'front' | 'back' = lastCut?.section_type === 'front' ? 'back' : 'front';
		const { page: startPage, relativeY: startRelY } = toPageCoordinates(startY);
		const { page: endPage, relativeY: endRelY } = toPageCoordinates(endY);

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
			'ankify'
		);

		selectionStart = null;
		currentMouseY = null;
		isSelecting = false;
	}

	// ── Cut operations ────────────────────────────────────────────────────

	function startResize(cut: Cut, edge: 'top' | 'bottom', event: MouseEvent) {
		event.stopPropagation();
		event.preventDefault();
		const coords = getContentCoordinatesFromEvent(event, { clampToBounds: true });
		if (!coords) return;
		resizeDrag = {
			cutId: cut.id,
			edge,
			absolute_y: cut.absolute_y ?? toAbsoluteY(cut.page_number, cut.y),
			absolute_height:
				cut.absolute_height ?? cut.height * (pageHeights[cut.page_number - 1] || 0),
			lastMouseY: coords.y
		};
	}

	function saveResizedCut() {
		if (!resizeDrag) return;
		const { page: startPage, relativeY: startRelY } = toPageCoordinates(resizeDrag.absolute_y);
		const { page: endPage, relativeY: endRelY } = toPageCoordinates(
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

	function handleUpdateCut(cutId: number, updates: Partial<Cut>) {
		cutStore.updateCut(cutId, updates);
	}

	async function handleDeleteCut(cutId: number) {
		await cutStore.deleteCut(cutId);
	}

	async function handleBatchDelete() {
		const ids = [...editor.selectedIds];
		for (const id of ids) await cutStore.deleteCut(id);
		editorStore.deselectAll();
	}

	function handleBatchSetType(type: 'front' | 'back' | 'exclude') {
		for (const id of editor.selectedIds) {
			cutStore.updateCut(id, { section_type: type });
		}
	}

	async function clearAllCuts() {
		if (!confirm(`Delete all ${cuts.length} cuts?`)) return;
		await cutStore.deleteAllCuts();
		toast.success('All sections cleared');
	}

	function handleDuplicateCut(cut: Cut) {
		const { id, created_at, updated_at, version, ...rest } = cut;
		cutStore.createCut(
			{ ...rest, section_order: cuts.length, label: `${rest.label ?? ''} (copy)`.trim() },
			'ankify'
		);
	}

	function scrollToCut(cut: Cut) {
		if (!scrollContainer) return;
		const cutY = cut.absolute_y || toAbsoluteY(cut.page_number, cut.y);
		scrollContainer.scrollTo({ top: cutY - 100, behavior: 'smooth' });
	}

	// ── Deck generation ───────────────────────────────────────────────────

	function triggerDownload(href: string, filename: string) {
		const a = document.createElement('a');
		a.href = href;
		a.download = filename;
		a.style.display = 'none';
		document.body.appendChild(a);
		a.click();
		a.remove();
	}

	async function generateDeck() {
		if (!book || generating) return;
		generating = true;
		const filename = `${book.title}.apkg`;
		let objectURL: string | null = null;
		try {
			const { blob } = await apiClient.generateDeck(bookId, `${book.title} - Anki Deck`);
			objectURL = URL.createObjectURL(blob);
			triggerDownload(objectURL, filename);
			toast.success('Deck download started');
		} catch {
			try {
				const fallbackURL = apiClient.getDeckDownloadURL(bookId, `${book.title} - Anki Deck`);
				triggerDownload(fallbackURL, filename);
				toast.success('Deck download started (fallback)');
			} catch {
				toast.error('Failed to generate deck');
			}
		} finally {
			if (objectURL) window.setTimeout(() => URL.revokeObjectURL(objectURL!), 10_000);
			window.setTimeout(() => (generating = false), 800);
		}
	}

	// ── Visual helpers ────────────────────────────────────────────────────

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
		switch (type) {
			case 'front':
				return 'Q';
			case 'back':
				return 'A';
			case 'exclude':
				return '✕';
			default:
				return '?';
		}
	}

	// ── Shortcut registry ─────────────────────────────────────────────────

	const shortcuts = createShortcutRegistry();

	shortcuts.add(
		{
			id: 'set-type-front',
			label: 'Set type: Question',
			category: 'cut',
			handler: () => selectedCut && cutStore.updateCut(selectedCut.id, { section_type: 'front' }),
			enabled: () => !!selectedCut
		},
		{ key: 'q' }
	);
	shortcuts.add(
		{
			id: 'set-type-back',
			label: 'Set type: Answer',
			category: 'cut',
			handler: () => selectedCut && cutStore.updateCut(selectedCut.id, { section_type: 'back' }),
			enabled: () => !!selectedCut
		},
		{ key: 'a' }
	);
	shortcuts.add(
		{
			id: 'set-type-exclude',
			label: 'Set type: Exclude',
			category: 'cut',
			handler: () => selectedCut && cutStore.updateCut(selectedCut.id, { section_type: 'exclude' }),
			enabled: () => !!selectedCut
		},
		{ key: 'e' }
	);
	shortcuts.add(
		{
			id: 'delete-cut',
			label: 'Delete selected cut',
			category: 'cut',
			handler: () => selectedCut && cutStore.deleteCut(selectedCut.id),
			enabled: () => !!selectedCut
		},
		{ key: 'Delete' }
	);
	shortcuts.add(
		{
			id: 'undo',
			label: 'Undo',
			category: 'edit',
			handler: () => cutStore.undo()
		},
		{ key: 'z', meta: true }
	);
	shortcuts.add(
		{
			id: 'redo',
			label: 'Redo',
			category: 'edit',
			handler: () => cutStore.redo()
		},
		{ key: 'z', meta: true, shift: true }
	);
	shortcuts.add(
		{
			id: 'deselect',
			label: 'Deselect all',
			category: 'cut',
			handler: () => editorStore.deselectAll()
		},
		{ key: 'Escape' }
	);
	shortcuts.add(
		{
			id: 'toggle-left-panel',
			label: 'Toggle left panel',
			category: 'view',
			handler: toggleLeftPanel
		},
		{ key: '[', meta: true }
	);
	shortcuts.add(
		{
			id: 'toggle-right-panel',
			label: 'Toggle right panel',
			category: 'view',
			handler: toggleRightPanel
		},
		{ key: ']', meta: true }
	);
	shortcuts.add(
		{
			id: 'preview',
			label: 'Preview cards',
			category: 'export',
			handler: () => (showPreview = true)
		},
		{ key: 'p', meta: true }
	);
	shortcuts.add(
		{
			id: 'generate-deck',
			label: 'Generate Anki deck',
			category: 'export',
			handler: generateDeck
		},
		{ key: 'e', meta: true, shift: true }
	);
	shortcuts.add(
		{
			id: 'command-palette',
			label: 'Open command palette',
			category: 'navigate',
			handler: () => (showCommandPalette = true)
		},
		{ key: 'k', meta: true }
	);
	shortcuts.add(
		{
			id: 'settings',
			label: 'Open settings',
			category: 'view',
			handler: () => (showSettings = true)
		},
		{ key: ',', meta: true }
	);

	// ── Global keydown dispatch ───────────────────────────────────────────

	$effect(() => {
		function handleKeydown(e: KeyboardEvent) {
			shortcuts.dispatch(e);
		}
		window.addEventListener('keydown', handleKeydown);
		return () => window.removeEventListener('keydown', handleKeydown);
	});

	// ── CutsNavigator ref ─────────────────────────────────────────────────

	let navigatorRef = $state<{ focusSearch: () => void } | undefined>(undefined);
</script>

<!-- Global mouse handlers -->
<svelte:window onmousemove={handleMouseMove} onmouseup={handleMouseUp} />

{#if initialLoading}
	<main class="flex min-h-[50vh] items-center justify-center">
		<p class="text-sm text-muted-foreground">Loading Ankify...</p>
	</main>
{:else if book}
	<!-- ── Header ──────────────────────────────────────────────────────── -->
	<header
		class="fixed left-0 right-0 top-0 z-50 border-b bg-background/95 backdrop-blur supports-backdrop-filter:bg-background/60"
	>
		<div class="flex items-center justify-between px-4 py-2">
			<div class="flex items-center gap-3">
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button
							variant="ghost"
							size="sm"
							class="gap-1.5"
							onclick={() => goto(`/tb/books/${bookId}`)}
						>
							<ArrowLeft class="size-4" />
							<span class="hidden sm:inline">Back</span>
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Back to book</Tooltip.Content>
				</Tooltip.Root>
				<div class="h-6 w-px bg-border"></div>
				<div>
					<h1 class="text-sm font-semibold leading-tight">{book.title}</h1>
					<div class="mt-0.5 flex items-center gap-1.5 text-[10px] text-muted-foreground">
						<span>{book.total_pages}p</span>
						<span class="opacity-40">·</span>
						<span class="flex items-center gap-1">
							<span class="inline-block size-1.5 rounded-full bg-primary"></span>
							{cuts.filter((c) => c.section_type === 'front').length}
						</span>
						<span class="flex items-center gap-1">
							<span class="inline-block size-1.5 rounded-full bg-success"></span>
							{cuts.filter((c) => c.section_type === 'back').length}
						</span>
						<span class="opacity-40">·</span>
						<span class="font-medium">{previewCards.length} cards</span>
					</div>
				</div>
			</div>
			<div class="flex items-center gap-2">
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="ghost" size="icon" class="size-8" onclick={toggleLeftPanel}>
							{#if leftPanelOpen}<PanelLeftClose class="size-4" />{:else}<PanelLeftOpen
									class="size-4"
								/>{/if}
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Toggle left panel</Tooltip.Content>
				</Tooltip.Root>
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="ghost" size="icon" class="size-8" onclick={toggleRightPanel}>
							{#if rightPanelOpen}<PanelRightClose class="size-4" />{:else}<PanelRightOpen
									class="size-4"
								/>{/if}
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Toggle right panel</Tooltip.Content>
				</Tooltip.Root>
				<div class="h-6 w-px bg-border"></div>
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button
							variant="ghost"
							size="icon"
							class="size-8"
							onclick={() => (showCommandPalette = true)}
						>
							<CommandIcon class="size-4" />
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Command palette (⌘K)</Tooltip.Content>
				</Tooltip.Root>
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button
							variant="ghost"
							size="icon"
							class="size-8"
							onclick={() => (showSettings = true)}
						>
							<Settings class="size-4" />
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Settings (⌘,)</Tooltip.Content>
				</Tooltip.Root>
				<div class="h-6 w-px bg-border"></div>
				<Button
					variant="outline"
					size="sm"
					class="h-7 text-xs text-destructive hover:text-destructive"
					onclick={clearAllCuts}
					disabled={cuts.length === 0}
				>
					Clear All
				</Button>
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button
							variant="outline"
							size="sm"
							class="h-7 text-xs"
							onclick={() => (showPreview = true)}
							disabled={cuts.filter((c) => c.section_type !== 'exclude').length === 0}
						>
							<Eye class="size-3.5" />
							Preview ({previewCards.length})
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Preview cards (⌘P)</Tooltip.Content>
				</Tooltip.Root>
				<Button
					size="sm"
					class="h-7 text-xs"
					onclick={generateDeck}
					disabled={generating ||
						cuts.filter((c) => c.section_type !== 'exclude').length === 0}
				>
					<Download class="size-3.5" />
					{generating ? 'Generating...' : 'Export'}
				</Button>
			</div>
		</div>
	</header>

	<!-- ── 3-Panel Layout ─────────────────────────────────────────────── -->
	<div class="flex h-screen pt-[49px] bg-background">
		<!-- Left Panel: CutsNavigator -->
		{#if leftPanelOpen}
			<div
				class="w-[260px] flex-shrink-0 border-r bg-background overflow-y-auto"
			>
				<CutsNavigator
					bind:this={navigatorRef}
					{cuts}
					{bookId}
					selectedIds={editor.selectedIds}
					onSelectCut={(cut) => {
						editorStore.selectCut(cut.id);
						scrollToCut(cut);
					}}
					onScrollToCut={scrollToCut}
					onBatchDelete={handleBatchDelete}
					onBatchSetType={handleBatchSetType}
					onDeselectAll={() => editorStore.deselectAll()}
				/>
			</div>
		{/if}

		<!-- Center Panel: PDF Continuous Scroll -->
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<div
			bind:this={scrollContainer}
			class="flex-1 overflow-y-auto bg-background scrollbar-thin scrollbar-thumb-white/10 scrollbar-track-transparent"
			onmousedown={handleMouseDown}
			onmouseleave={handleMouseLeave}
			role="application"
			aria-label="PDF page viewer and section selector"
		>
			<div class="mx-auto max-w-4xl py-10 px-8">
				<div
					bind:this={pdfContentRef}
					class="relative overflow-hidden rounded-xl shadow-[0_8px_60px_rgba(0,0,0,0.5),0_2px_16px_rgba(0,0,0,0.3)] cursor-crosshair"
				>
					<!-- Crosshair guides -->
					{#if cursorX !== null && cursorY !== null && cursorClientX !== null && cursorClientY !== null}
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

					<!-- Cut overlays -->
					{#each cuts as cut (cut.id)}
						{@const isDragging = resizeDrag?.cutId === cut.id}
						{@const cutY = isDragging
							? resizeDrag!.absolute_y
							: (cut.absolute_y || toAbsoluteY(cut.page_number, cut.y))}
						{@const cutHeight = isDragging
							? resizeDrag!.absolute_height
							: (cut.absolute_height || cut.height * (pageHeights[cut.page_number - 1] || 0))}
						{@const isSelected = editor.selectedIds.has(cut.id)}

						<!-- Group wrapper: shared hover state for cut + delete button -->
						<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
						<div
							class="group/cut absolute left-0 right-0"
							style="top: {cutY}px; height: {cutHeight}px; z-index: {isSelected ? 10 : 5};"
							onmousedown={(e) => e.stopPropagation()}
						>
							<!-- Main selectable area -->
							<button
								class="absolute inset-0 border-2 {isDragging ? '' : 'transition-all duration-150'} {getCutColor(cut.section_type)} {isSelected ? 'ring-2 ring-inset ring-primary/60' : ''}"
								onclick={(e) => {
									e.stopPropagation();
									editorStore.selectCut(cut.id, e.shiftKey);
								}}
							>
								<!-- Type + label badge -->
								<div class="absolute left-2 top-1.5 flex items-center gap-1.5 select-none pointer-events-none">
									<span
										class="inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-bold tracking-wide shadow-sm {cut.section_type === 'front' ? 'bg-primary text-primary-foreground' : cut.section_type === 'back' ? 'bg-success text-success-foreground' : 'bg-destructive text-destructive-foreground'}"
									>
										{getCutLabel(cut.section_type)}
									</span>
									{#if cut.label}
										<span class="max-w-[100px] truncate rounded bg-black/40 px-1.5 py-0.5 text-[10px] text-white/90 backdrop-blur-sm">
											{cut.label}
										</span>
									{/if}
								</div>

								<!-- Top resize handle -->
								<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
								<div
									class="absolute -top-1.5 left-0 right-0 h-3 cursor-ns-resize opacity-0 transition-opacity group-hover/cut:opacity-100 flex items-center justify-center"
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

								<!-- Bottom resize handle -->
								<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
								<div
									class="absolute -bottom-1.5 left-0 right-0 h-3 cursor-ns-resize opacity-0 transition-opacity group-hover/cut:opacity-100 flex items-center justify-center"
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

							<!-- Delete button (inside group/cut div — responds to group hover) -->
							<button
								class="absolute right-1.5 top-1.5 z-10 flex size-5 items-center justify-center rounded-full bg-destructive text-[11px] font-bold text-destructive-foreground opacity-0 shadow-md transition-opacity group-hover/cut:opacity-90 hover:bg-destructive/90"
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

		<!-- Right Panel: CutEditor + LiveCardPreview -->
		{#if rightPanelOpen}
			<div class="w-[340px] flex-shrink-0 border-l bg-background overflow-y-auto">
				<CutEditor
					cut={selectedCut}
					onUpdateCut={handleUpdateCut}
					onDeleteCut={handleDeleteCut}
					onDuplicateCut={(cut) => handleDuplicateCut(cut)}
					onClose={() => editorStore.deselectAll()}
				/>
				<LiveCardPreview cut={selectedCut} {pairedCut} {bookId} />
			</div>
		{/if}
	</div>
{/if}

<!-- ── Command Palette ─────────────────────────────────────────────────── -->
<CommandPalette
	bind:open={showCommandPalette}
	actions={shortcuts.getActions()}
	getShortcutFor={(id) => shortcuts.getShortcutFor(id)}
	onExecute={(id) => shortcuts.execute(id)}
	onOpenChange={(open) => (showCommandPalette = open)}
/>

<!-- ── Preview Dialog ──────────────────────────────────────────────────── -->
<Dialog.Root bind:open={showPreview}>
	<Dialog.Content class="flex max-h-[90vh] max-w-xl flex-col" showCloseButton>
		<Dialog.Header>
			<Dialog.Title>{previewCards.length} Cards</Dialog.Title>
		</Dialog.Header>
		<div class="flex-1 overflow-y-auto p-4" style="max-height: calc(90vh - 140px);">
			{#each previewCards as card, i}
				<div class="mb-8 {i > 0 ? 'border-t border-border pt-8' : ''}">
					<div class="mb-4 text-xs font-semibold uppercase text-muted-foreground">
						Card #{card.number}
					</div>
					<div class="mb-1 text-xs text-muted-foreground">Front</div>
					{#if card.front.some((c) => c.front_text)}
						<p class="mb-2 text-sm text-foreground">
							{card.front
								.filter((c) => c.front_text)
								.map((c) => c.front_text)
								.join(' ')}
						</p>
					{/if}
					{#if card.frontImageUrl}
						<img
							src={card.frontImageUrl}
							alt="Front"
							style="display: block; width: 100%; height: auto;"
						/>
					{:else}
						<div class="text-xs text-muted-foreground">Loading...</div>
					{/if}
					{#if card.back.length > 0}
						<div class="mb-1 mt-4 text-xs text-muted-foreground">Back</div>
						{#if card.back.some((c) => c.back_text)}
							<p class="mb-2 text-sm text-foreground">
								{card.back
									.filter((c) => c.back_text)
									.map((c) => c.back_text)
									.join(' ')}
							</p>
						{/if}
						{#if card.backImageUrl}
							<img
								src={card.backImageUrl}
								alt="Back"
								style="display: block; width: 100%; height: auto;"
							/>
						{:else}
							<div class="text-xs text-muted-foreground">Loading...</div>
						{/if}
					{/if}
				</div>
			{:else}
				<div class="py-8 text-center text-sm text-muted-foreground">No cards yet</div>
			{/each}
		</div>
		<Dialog.Footer>
			<Button variant="outline" onclick={() => (showPreview = false)}>Close</Button>
			<Button
				onclick={() => {
					showPreview = false;
					generateDeck();
				}}
				disabled={previewCards.length === 0}
			>
				Export to Anki
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>

<!-- ── Settings Dialog ─────────────────────────────────────────────────── -->
<Dialog.Root bind:open={showSettings}>
	<Dialog.Content class="max-w-md" showCloseButton>
		<Dialog.Header>
			<Dialog.Title>Settings</Dialog.Title>
			<Dialog.Description>Customize your workflow</Dialog.Description>
		</Dialog.Header>
		<div class="space-y-6 py-4">
			<div>
				<h3 class="mb-3 text-sm font-bold uppercase tracking-wide text-foreground">
					Selection Mode
				</h3>
				<div class="space-y-3">
					{#each [
						{
							id: 'click-drag',
							label: 'Click & Drag',
							desc: 'Click and hold, then drag to select a region.'
						},
						{
							id: 'double-click',
							label: 'Double Click',
							desc: 'Click to set start, click again to set end.'
						},
						{
							id: 'continuous',
							label: 'Continuous',
							desc: 'Auto-starts from last section. No gaps.'
						}
					] as mode}
						<button
							onclick={() => (selectionMode = mode.id as 'click-drag' | 'double-click' | 'continuous')}
							class="w-full rounded-xl border-2 p-3 text-left transition-all {selectionMode ===
							mode.id
								? 'border-primary bg-primary/10'
								: 'border-border hover:border-muted-foreground/30 hover:bg-muted'}"
						>
							<div class="flex items-start gap-3">
								<div
									class="mt-0.5 flex size-4 items-center justify-center rounded-full border-2 {selectionMode ===
									mode.id
										? 'border-primary bg-primary'
										: 'border-muted-foreground/40'}"
								>
									{#if selectionMode === mode.id}
										<div class="size-1.5 rounded-full bg-white"></div>
									{/if}
								</div>
								<div class="flex-1">
									<div class="text-sm font-semibold text-foreground">{mode.label}</div>
									<div class="text-xs text-muted-foreground">{mode.desc}</div>
								</div>
							</div>
						</button>
					{/each}
				</div>
			</div>
		</div>
		<Dialog.Footer>
			<Button onclick={() => (showSettings = false)}>Done</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>
