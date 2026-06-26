<script lang="ts">
	import { tick, untrack } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import {
		documentGraph,
		workspace,
		type DocumentPreviewScope
	} from '$lib/tb/stores/bookWorkspace';
	import {
		getSectionRenderCache,
		prefetchPageImages,
		setSectionRenderCache
	} from './documentPreviewEngine';
	import Layers3 from '@lucide/svelte/icons/layers-3';
	import ArrowRight from '@lucide/svelte/icons/arrow-right';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import BookOpenText from '@lucide/svelte/icons/book-open-text';
	import FileText from '@lucide/svelte/icons/file-text';
	import LocateFixed from '@lucide/svelte/icons/locate-fixed';
	import Blend from '@lucide/svelte/icons/blend';
	import Focus from '@lucide/svelte/icons/focus';

	interface Props {
		bookId: number;
		scope: DocumentPreviewScope | null;
	}

	let { bookId, scope }: Props = $props();

	const PLACEHOLDER_HEIGHT = 1180;
	const WINDOW_BUFFER = 2;

	let scrollContainer = $state<HTMLDivElement | null>(null);
	let scrollTop = $state(0);
	let viewportHeight = $state(0);
	let pageHeights = $state<Record<number, number>>({});
	let currentPageNumber = $state<number | null>(null);
	let lastKnownPageNumber = $state<number | null>(null);
	let saveTimer = $state<number | null>(null);

	let graph = $derived($documentGraph);
	let currentPreviewMode = $derived($workspace.previewMode);

	function getPageHeight(pageNumber: number) {
		return pageHeights[pageNumber] ?? PLACEHOLDER_HEIGHT;
	}

	let pageLayout = $derived.by(() => {
		const pageNumbers = scope?.pageNumbers ?? [];
		const offsets: number[] = [];
		let cursor = 0;
		for (const pageNumber of pageNumbers) {
			offsets.push(cursor);
			cursor += getPageHeight(pageNumber);
		}
		return {
			offsets,
			totalHeight: cursor
		};
	});

	function findPageIndexAtOffset(offset: number): number {
		const pageNumbers = scope?.pageNumbers ?? [];
		if (pageNumbers.length === 0) return -1;

		let low = 0;
		let high = pageNumbers.length - 1;
		while (low <= high) {
			const mid = Math.floor((low + high) / 2);
			const start = pageLayout.offsets[mid] ?? 0;
			const end = start + getPageHeight(pageNumbers[mid]);
			if (offset < start) {
				high = mid - 1;
			} else if (offset >= end) {
				low = mid + 1;
			} else {
				return mid;
			}
		}

		return Math.max(0, Math.min(pageNumbers.length - 1, low));
	}

	function findNearestVisiblePage(offset = scrollTop + viewportHeight * 0.35): number | null {
		const pageNumbers = scope?.pageNumbers ?? [];
		if (pageNumbers.length === 0) return null;
		const index = findPageIndexAtOffset(offset);
		return pageNumbers[index] ?? null;
	}

	function offsetForPage(pageNumber: number | null): number {
		if (!scope || pageNumber == null) return 0;
		const index = scope.pageNumbers.indexOf(pageNumber);
		return index >= 0 ? (pageLayout.offsets[index] ?? 0) : 0;
	}

	function scrollToPage(pageNumber: number | null) {
		if (!scrollContainer || pageNumber == null) return;
		scrollContainer.scrollTop = offsetForPage(pageNumber);
	}

	function resolveReadingChapterId(pageNumber: number | null): number | null {
		if (!scope) return null;
		if (pageNumber == null) return scope.focusNode.id;
		const candidateId = graph.pageToIncludedNodeId[pageNumber];
		if (candidateId && scope.sections.some((section) => section.id === candidateId)) {
			return candidateId;
		}
		return scope.focusNode.id;
	}

	function syncReadingPosition() {
		const nextPageNumber = findNearestVisiblePage();
		currentPageNumber = nextPageNumber;
		lastKnownPageNumber = nextPageNumber;
		workspace.setReadingChapter(resolveReadingChapterId(nextPageNumber));
	}

	function persistScopePosition(scopeKey: string, fallbackPage: number | null = null) {
		if (!scrollContainer) return;
		const pageNumber = currentPageNumber ?? lastKnownPageNumber ?? fallbackPage;
		setSectionRenderCache(scopeKey, {
			scrollTop: scrollContainer.scrollTop,
			pageNumber,
			lastVisiblePage: pageNumber,
			pageHeights
		});
		workspace.rememberPreviewPosition(scopeKey, scrollContainer.scrollTop, pageNumber);
	}

	function queuePositionSave() {
		if (!scope || typeof window === 'undefined') return;
		if (saveTimer) window.clearTimeout(saveTimer);
		saveTimer = window.setTimeout(() => {
			persistScopePosition(scope.key);
			saveTimer = null;
		}, 140);
	}

	function handleScroll() {
		if (!scrollContainer || !scope) return;
		scrollTop = scrollContainer.scrollTop;
		viewportHeight = scrollContainer.clientHeight;
		syncReadingPosition();
		queuePositionSave();
	}

	function onImageLoad(pageNumber: number, img: HTMLImageElement) {
		const nextHeight = img.getBoundingClientRect().height || PLACEHOLDER_HEIGHT;
		if (pageHeights[pageNumber] === nextHeight) return;
		pageHeights = {
			...pageHeights,
			[pageNumber]: nextHeight
		};
		if (scope) {
			setSectionRenderCache(scope.key, {
				pageHeights: { [pageNumber]: nextHeight }
			});
		}
	}

	function formatBoundaryTitles(titles: string[]) {
		if (titles.length <= 2) return titles.join(' · ');
		return `${titles.slice(0, 2).join(' · ')} +${titles.length - 2}`;
	}

	function moveSection(direction: -1 | 1) {
		if (!scope) return;
		const sectionIds = scope.sections.map((section) => section.id);
		const currentSectionId = $workspace.readingChapterId ?? scope.focusNode.id;
		const currentIndex = Math.max(0, sectionIds.indexOf(currentSectionId));
		const nextIndex = Math.max(0, Math.min(sectionIds.length - 1, currentIndex + direction));
		const nextSection = scope.sections[nextIndex];
		if (!nextSection || nextSection.id === currentSectionId) return;
		workspace.setActiveChapter(nextSection.id, 'isolated');
	}

	let mountedRange = $derived.by(() => {
		const pageNumbers = scope?.pageNumbers ?? [];
		if (pageNumbers.length === 0) {
			return { start: 0, end: -1 };
		}

		const visibleTop = Math.max(0, scrollTop - viewportHeight * 0.75);
		const visibleBottom = scrollTop + Math.max(viewportHeight, 1) * 1.75;
		return {
			start: Math.max(0, findPageIndexAtOffset(visibleTop) - WINDOW_BUFFER),
			end: Math.min(pageNumbers.length - 1, findPageIndexAtOffset(visibleBottom) + WINDOW_BUFFER)
		};
	});

	let mountedPages = $derived.by(() => {
		const pageNumbers = scope?.pageNumbers ?? [];
		const mounted = new Set<number>();
		for (let index = mountedRange.start; index <= mountedRange.end; index++) {
			const pageNumber = pageNumbers[index];
			if (pageNumber != null) mounted.add(pageNumber);
		}
		if (scope?.targetPage != null) mounted.add(scope.targetPage);
		return mounted;
	});

	let currentSection = $derived.by(() => {
		if (!scope) return null;
		const readingChapterId = resolveReadingChapterId(currentPageNumber);
		return (
			scope.sections.find((section) => section.id === readingChapterId) ?? scope.focusNode
		);
	});

	let boundaryStarts = $derived.by(() => {
		const starts = new Map<number, string[]>();
		if (!scope) return starts;
		for (const section of scope.sections) {
			const startPage = scope.pageNumbers.find(
				(page) => page >= section.start_page && page <= section.end_page
			);
			if (startPage == null) continue;
			const titles = starts.get(startPage) ?? [];
			titles.push(section.title);
			starts.set(startPage, titles);
		}
		return starts;
	});

	let boundaryEnds = $derived.by(() => {
		const ends = new Map<number, string[]>();
		if (!scope) return ends;
		for (const section of scope.sections) {
			const endPage = [...scope.pageNumbers]
				.reverse()
				.find((page) => page <= section.end_page && page >= section.start_page);
			if (endPage == null) continue;
			const titles = ends.get(endPage) ?? [];
			titles.push(section.title);
			ends.set(endPage, titles);
		}
		return ends;
	});

	let focusPageRange = $derived.by(() => {
		if (!scope) return new Set<number>();
		return new Set(
			scope.pageNumbers.filter(
				(page) => page >= scope.focusNode.start_page && page <= scope.focusNode.end_page
			)
		);
	});

	let nextLikelyPages = $derived.by(() => {
		if (!scope) return [];
		const readingId = currentSection?.id ?? scope.focusNode.id;
		const currentIndex = scope.sections.findIndex((section) => section.id === readingId);
		const nextSection = currentIndex >= 0 ? scope.sections[currentIndex + 1] : null;
		if (!nextSection) return [];
		return scope.pageNumbers
			.filter((page) => page >= nextSection.start_page && page <= nextSection.end_page)
			.slice(0, 2);
	});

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
		const scopeKey = scope?.key ?? null;
		if (!scopeKey) {
			workspace.setReadingChapter(null);
			return;
		}
		const activeScope = scope;
		if (!activeScope) return;

		const cached = getSectionRenderCache(scopeKey);
		const remembered = untrack(() => $workspace.previewMemory[scopeKey] ?? null);
		const carryOverPage =
			lastKnownPageNumber && activeScope.pageNumbers.includes(lastKnownPageNumber)
				? lastKnownPageNumber
				: null;
		const fallbackTargetPage = activeScope.targetPage;

		pageHeights = { ...(cached?.pageHeights ?? {}) };
		currentPageNumber =
			remembered?.pageNumber ?? cached?.pageNumber ?? activeScope.targetPage;

		tick().then(() => {
			if (!scrollContainer || scope?.key !== scopeKey) return;
			viewportHeight = scrollContainer.clientHeight;
			if (remembered) {
				scrollContainer.scrollTop = remembered.scrollTop;
			} else if (cached) {
				scrollContainer.scrollTop = cached.scrollTop;
			} else {
				scrollToPage(carryOverPage ?? activeScope.targetPage);
			}
			handleScroll();
		});

		return () => {
			if (scopeKey) persistScopePosition(scopeKey, fallbackTargetPage);
		};
	});

	$effect(() => {
		if (!scope) return;
		const initialPages = scope.pageNumbers.slice(
			Math.max(0, scope.targetPage ? scope.pageNumbers.indexOf(scope.targetPage) : 0),
			Math.max(3, (scope.targetPage ? scope.pageNumbers.indexOf(scope.targetPage) : 0) + 3)
		);
		prefetchPageImages(
			[...initialPages, ...nextLikelyPages].map((page) =>
				apiClient.getPageImageURL(bookId, page)
			)
		);
	});

	$effect(() => {
		if (!scope || typeof window === 'undefined') return;
		const onKeydown = (event: KeyboardEvent) => {
			const target = event.target as HTMLElement | null;
			if (
				target &&
				(target.tagName === 'INPUT' ||
					target.tagName === 'TEXTAREA' ||
					target.isContentEditable)
			) {
				return;
			}

			if (event.key === 'j') {
				event.preventDefault();
				moveSection(1);
			}
			if (event.key === 'k') {
				event.preventDefault();
				moveSection(-1);
			}
			if (event.key === 'm') {
				event.preventDefault();
				workspace.setPreviewMode(
					currentPreviewMode === 'merged' ? 'isolated' : 'merged'
				);
			}
		};

		window.addEventListener('keydown', onKeydown);
		return () => window.removeEventListener('keydown', onKeydown);
	});
</script>

<div class="flex h-full min-h-[32rem] flex-col overflow-hidden rounded-2xl border bg-card shadow-sm">
	<div class="border-b bg-muted/20 px-5 py-4">
		{#if scope}
			<div class="flex flex-wrap items-start justify-between gap-3">
				<div class="min-w-0">
					<p class="text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
						Document Engine
					</p>
					<div class="mt-1 flex items-center gap-2">
						<h3 class="truncate text-base font-semibold">{scope.scopeNode.title}</h3>
						{#if scope.unit.root.status === 'split'}
							<span class="inline-flex items-center gap-1 rounded-full bg-success/10 px-2 py-0.5 text-[11px] font-medium text-success">
								<CheckCircle2 class="size-3" />
								Split
							</span>
						{/if}
					</div>
					<p class="mt-1 text-sm text-muted-foreground">
						{scope.mode === 'merged' ? 'Merged unit preview' : 'Isolated section preview'} ·
						Pages {scope.scopeNode.start_page}-{scope.scopeNode.end_page} ·
						{scope.includedPages} included page{scope.includedPages === 1 ? '' : 's'}
					</p>
					{#if scope.focusNode.id !== scope.unit.root.id}
						<p class="mt-2 inline-flex max-w-full items-center gap-1 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary">
							<FileText class="size-3" />
							<span class="truncate">{scope.focusNode.title}</span>
							<ArrowRight class="size-3 shrink-0" />
							<span class="truncate">{scope.unit.root.title}</span>
						</p>
					{/if}
				</div>

				<div class="flex flex-wrap items-center gap-2">
					<div class="inline-flex rounded-full border bg-background p-1">
						<button
							type="button"
							class="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-medium transition {currentPreviewMode === 'merged'
								? 'bg-primary text-primary-foreground'
								: 'text-muted-foreground hover:bg-muted'}"
							onclick={() => workspace.setPreviewMode('merged')}
						>
							<Blend class="size-3" />
							Merged
						</button>
						<button
							type="button"
							class="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-medium transition {currentPreviewMode === 'isolated'
								? 'bg-primary text-primary-foreground'
								: 'text-muted-foreground hover:bg-muted'}"
							onclick={() => workspace.setPreviewMode('isolated')}
							disabled={scope.focusNode.id === scope.unit.root.id}
						>
							<Focus class="size-3" />
							Isolated
						</button>
					</div>
					<span class="inline-flex items-center gap-1 rounded-full border bg-background px-2.5 py-1 text-xs text-muted-foreground">
						<Layers3 class="size-3" />
						{scope.sections.length} indexed section{scope.sections.length === 1 ? '' : 's'}
					</span>
				</div>
			</div>

			<div class="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
				<span class="inline-flex items-center gap-1 rounded-full bg-background px-2.5 py-1">
					<BookOpenText class="size-3" />
					Current: {currentSection?.title ?? scope.focusNode.title}
				</span>
				<span class="inline-flex items-center gap-1 rounded-full bg-background px-2.5 py-1">
					<LocateFixed class="size-3" />
					Page {currentPageNumber ?? scope.targetPage ?? '...'}
				</span>
				<span class="rounded-full bg-background px-2.5 py-1">Hotkeys: `j` / `k` / `m`</span>
			</div>
		{:else}
			<p class="text-sm text-muted-foreground">
				Select an included chapter or section to open it here.
			</p>
		{/if}
	</div>

	{#if scope}
		{#if scope.pageNumbers.length === 0}
			<div class="flex flex-1 items-center justify-center px-6 text-center text-sm text-muted-foreground">
				This preview scope has no included pages.
			</div>
		{:else}
			<div bind:this={scrollContainer} class="min-h-0 flex-1 overflow-y-auto bg-muted/10" onscroll={handleScroll}>
				<div class="mx-auto flex w-full max-w-5xl flex-col gap-5 px-5 py-5">
					{#each scope.pageNumbers as pageNumber (pageNumber)}
						{@const pageStartBoundaries = boundaryStarts.get(pageNumber) ?? []}
						{@const pageEndBoundaries = boundaryEnds.get(pageNumber) ?? []}
						{@const isFocusPage = focusPageRange.has(pageNumber)}
						{@const isCurrentPage = currentPageNumber === pageNumber}
						<section class="space-y-2" data-page={pageNumber}>
							<div class="flex flex-wrap items-center justify-between gap-2 px-1">
								<div class="flex flex-wrap items-center gap-2 text-xs">
									<span class="rounded-full border bg-background px-2 py-0.5 font-medium">
										Page {pageNumber}
									</span>
									{#if isCurrentPage}
										<span class="rounded-full bg-info/10 px-2 py-0.5 font-medium text-info">
											Reading
										</span>
									{/if}
									{#if isFocusPage}
										<span class="rounded-full bg-primary/10 px-2 py-0.5 font-medium text-primary">
											Selection range
										</span>
									{/if}
								</div>
								{#if pageStartBoundaries.length > 0}
									<span class="truncate rounded-full bg-primary/10 px-2 py-0.5 text-[11px] font-medium text-primary">
										Start: {formatBoundaryTitles(pageStartBoundaries)}
									</span>
								{/if}
							</div>

							<div
								class="overflow-hidden rounded-xl border bg-background shadow-sm transition-colors {isCurrentPage
									? 'border-info/40 ring-1 ring-info/15'
									: isFocusPage
										? 'border-primary/45 ring-1 ring-primary/15'
										: 'border-border'}"
							>
								{#if mountedPages.has(pageNumber)}
									<img
										src={apiClient.getPageImageURL(bookId, pageNumber)}
										alt="PDF page {pageNumber}"
										class="block w-full bg-white"
										loading="lazy"
										decoding="async"
										onload={(event) =>
											onImageLoad(pageNumber, event.currentTarget as HTMLImageElement)}
									/>
								{:else}
									<div
										class="w-full bg-muted/50"
										style="height: {getPageHeight(pageNumber)}px"
									></div>
								{/if}
							</div>

							{#if pageEndBoundaries.length > 0}
								<div class="flex justify-end px-1">
									<span class="truncate rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
										End: {formatBoundaryTitles(pageEndBoundaries)}
									</span>
								</div>
							{/if}
						</section>
					{/each}
				</div>
			</div>
		{/if}
	{:else}
		<div class="flex flex-1 items-center justify-center px-6 text-center text-sm text-muted-foreground">
			Only included content opens in the document engine. Add a node back from the sidebar
			to bring it into preview and pipeline flow.
		</div>
	{/if}
</div>
