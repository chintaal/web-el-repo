<script lang="ts">
	import { apiClient } from '$lib/api/client';
	import { workspace, chapterList } from '$lib/tb/stores/bookWorkspace';
	import { toast } from '$lib/stores/toast';
	import type { Chapter } from '$lib/api/client';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import Download from '@lucide/svelte/icons/download';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import FileText from '@lucide/svelte/icons/file-text';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Scissors from '@lucide/svelte/icons/scissors';
	import PackageOpen from '@lucide/svelte/icons/package-open';
	import ArchiveIcon from '@lucide/svelte/icons/archive';
	import {
		Empty,
		EmptyHeader,
		EmptyMedia,
		EmptyTitle,
		EmptyDescription
	} from '$lib/components/ui/empty/index.js';
	import { a11y } from '$lib/design/motion';
	import { cn } from '$lib/utils.js';

	let { data } = $props();

	let bookId = $derived(data.bookId);
	let book = $derived($workspace.book);
	let chapters = $derived($chapterList);
	let flatChapters = $derived(chapters.filter((c) => !c.excluded).sort((a, b) => a.order - b.order));

	// Selected chapter for preview
	let selectedChapterId = $state<number | null>(null);
	let selectedChapter = $derived(flatChapters.find((c) => c.id === selectedChapterId) ?? null);

	// Preview paging within the selected chapter
	let previewPage = $state(0); // index within chapter pages
	let previewPageNumbers = $derived.by(() => {
		if (!selectedChapter) return [];
		const start = selectedChapter.start_page;
		const end = selectedChapter.end_page;
		const pages: number[] = [];
		for (let p = start; p <= end; p++) pages.push(p);
		return pages;
	});
	let currentPageNumber = $derived(previewPageNumbers[previewPage] ?? null);

	$effect(() => {
		// Reset preview page when selection changes
		selectedChapterId;
		previewPage = 0;
	});

	// Per-chapter download loading state
	let downloadingId = $state<number | null>(null);
	// Bulk split loading
	let isSplittingAll = $state(false);
	let isDownloadingZip = $state(false);

	const LEVEL_LABELS: Record<number, string> = {
		0: 'Chapter',
		1: 'Section',
		2: 'Subsection',
		3: 'Topic'
	};

	const LEVEL_COLORS: Record<number, string> = {
		0: 'bg-primary/15 text-primary border-primary/25',
		1: 'bg-primary/15 text-primary border-primary/25',
		2: 'bg-primary/10 text-primary/80 border-primary/15',
		3: 'bg-muted text-muted-foreground border-border'
	};

	function pageCount(ch: Chapter): number {
		return ch.end_page - ch.start_page + 1;
	}

	async function downloadChapter(chapter: Chapter) {
		if (downloadingId !== null) return;
		downloadingId = chapter.id;
		try {
			// If the chapter hasn't been split yet, split it first
			if (chapter.status !== 'split') {
				await apiClient.splitChapters(bookId, [chapter.id]);
				await workspace.refresh(bookId);
			}
			const blob = await apiClient.downloadChapterPdf(chapter.id);
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${chapter.title ?? 'chapter'}.pdf`;
			a.click();
			URL.revokeObjectURL(url);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Download failed');
		} finally {
			downloadingId = null;
		}
	}

	async function splitAll() {
		if (isSplittingAll) return;
		isSplittingAll = true;
		try {
			await apiClient.splitChapters(bookId);
			await workspace.refresh(bookId);
			toast.success('All chapters split successfully');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Split failed');
		} finally {
			isSplittingAll = false;
		}
	}

	async function downloadAllZip() {
		if (isDownloadingZip || splitCount === 0) return;
		isDownloadingZip = true;
		try {
			const blob = await apiClient.downloadAllChaptersZip(bookId);
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			const safeTitle = (book?.title?.trim() || `book_${bookId}`).replace(/[\\/:*?"<>|]/g, '_');
			a.download = `${safeTitle}_chapters.zip`;
			a.click();
			URL.revokeObjectURL(url);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'ZIP download failed');
		} finally {
			isDownloadingZip = false;
		}
	}

	let splitCount = $derived(flatChapters.filter((c) => c.status === 'split').length);
	let unsplitCount = $derived(flatChapters.length - splitCount);
</script>

<div class="flex h-[calc(100vh-88px)] overflow-hidden">
	<!-- Left: chapter list -->
	<aside class="flex w-72 shrink-0 flex-col border-r bg-muted/30">
		<!-- Header -->
		<div class="border-b px-4 py-3">
			<div class="flex items-center justify-between">
				<h2 class="text-sm font-semibold">Splits</h2>
				<span class="text-xs text-muted-foreground">{flatChapters.length} sections</span>
			</div>
			{#if flatChapters.length > 0}
				<div class="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
					<span class="text-success">{splitCount} split</span>
					{#if unsplitCount > 0}
						<span>·</span>
						<span>{unsplitCount} pending</span>
					{/if}
				</div>
			{/if}
		</div>

		<!-- Bulk actions -->
		{#if unsplitCount > 0 || splitCount > 0}
			<div class="space-y-2 border-b px-3 py-2">
				{#if unsplitCount > 0}
					<Button
						variant="outline"
						size="sm"
						class="w-full gap-2 text-xs"
						onclick={splitAll}
						disabled={isSplittingAll}
					>
						{#if isSplittingAll}
							<Loader2 class="h-3 w-3 animate-spin" />
							Splitting…
						{:else}
							<Scissors class="h-3 w-3" />
							Split All ({unsplitCount} pending)
						{/if}
					</Button>
				{/if}
				{#if splitCount > 0}
					<Button
						variant="outline"
						size="sm"
						class="w-full gap-2 text-xs"
						onclick={downloadAllZip}
						disabled={isDownloadingZip}
					>
						{#if isDownloadingZip}
							<Loader2 class="h-3 w-3 animate-spin" />
							Preparing ZIP…
						{:else}
							<ArchiveIcon class="h-3 w-3" />
							Download All ({splitCount} PDFs)
						{/if}
					</Button>
				{/if}
			</div>
		{/if}

		<!-- Chapter list scroll area -->
		<div class="min-h-0 flex-1 overflow-y-auto">
			{#if flatChapters.length === 0}
				<Empty class="px-4 py-12">
					<EmptyHeader>
						<EmptyMedia variant="icon">
							<PackageOpen class="h-5 w-5" />
						</EmptyMedia>
						<EmptyTitle>No chapters detected yet</EmptyTitle>
						<EmptyDescription>Use the Splitter tab to detect chapters first.</EmptyDescription>
					</EmptyHeader>
				</Empty>
			{:else}
				{#each flatChapters as chapter (chapter.id)}
					{@const isSelected = chapter.id === selectedChapterId}
					{@const isSplit = chapter.status === 'split'}
					{@const isDownloading = downloadingId === chapter.id}
					<!-- svelte-ignore a11y_interactive_supports_focus -->
					<div
						role="option"
						tabindex="0"
						aria-selected={isSelected}
						class={cn(
							'group flex w-full cursor-pointer flex-col gap-1 border-b px-4 py-3 text-left transition-colors hover:bg-accent/50',
							isSelected ? 'bg-accent' : '',
							a11y.focusRing
						)}
						onclick={() => (selectedChapterId = chapter.id)}
						onkeydown={(e) => {
							if (e.key === 'Enter' || e.key === ' ') {
								e.preventDefault();
								selectedChapterId = chapter.id;
							}
						}}
					>
						<!-- Title row -->
						<div class="flex items-start gap-2">
							<span
								class="mt-0.5 shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-medium {LEVEL_COLORS[
									chapter.level ?? 0
								]}"
							>
								{LEVEL_LABELS[chapter.level ?? 0]}
							</span>
							<span class="min-w-0 flex-1 text-xs font-medium leading-snug"
								>{chapter.title ?? 'Untitled'}</span
							>
						</div>

						<!-- Meta row -->
						<div class="flex items-center justify-between pl-1">
							<span class="text-[11px] text-muted-foreground">
								pp. {chapter.start_page}–{chapter.end_page}
								<span class="text-muted-foreground/60">({pageCount(chapter)} pages)</span>
							</span>
							{#if isSplit}
								<span class="text-[10px] font-medium text-success">✓ split</span>
							{/if}
						</div>

						<!-- Download button (visible on hover or when selected) -->
						<div class="flex justify-end opacity-0 transition-opacity group-hover:opacity-100 {isSelected ? 'opacity-100' : ''}">
							<button
								class="flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-medium text-primary transition-colors hover:bg-primary/10 disabled:opacity-50"
								onclick={(e) => {
									e.stopPropagation();
									downloadChapter(chapter);
								}}
								disabled={isDownloading}
							>
								{#if isDownloading}
									<Loader2 class="h-3 w-3 animate-spin" />
									Downloading…
								{:else}
									<Download class="h-3 w-3" />
									{isSplit ? 'Download' : 'Split & Download'}
								{/if}
							</button>
						</div>
					</div>
				{/each}
			{/if}
		</div>
	</aside>

	<!-- Right: PDF preview -->
	<div class="flex min-w-0 flex-1 flex-col bg-muted/10">
		{#if selectedChapter === null}
			<Empty class="h-full">
				<EmptyHeader>
					<EmptyMedia variant="icon">
						<FileText class="h-5 w-5" />
					</EmptyMedia>
					<EmptyTitle>Select a section to preview</EmptyTitle>
					<EmptyDescription>Choose any chapter from the list on the left.</EmptyDescription>
				</EmptyHeader>
			</Empty>
		{:else}
			<!-- Preview header -->
			<div class="flex items-center gap-3 border-b bg-background/80 px-5 py-3 backdrop-blur">
				<div class="min-w-0 flex-1">
					<p class="truncate text-sm font-semibold">{selectedChapter.title ?? 'Untitled'}</p>
					<p class="text-xs text-muted-foreground">
						Pages {selectedChapter.start_page}–{selectedChapter.end_page} &middot; {pageCount(
							selectedChapter
						)} pages
					</p>
				</div>
				<Button
					variant="default"
					size="sm"
					class="gap-2 shrink-0"
					onclick={() => downloadChapter(selectedChapter!)}
					disabled={downloadingId === selectedChapter.id}
				>
					{#if downloadingId === selectedChapter.id}
						<Loader2 class="h-3.5 w-3.5 animate-spin" />
						{selectedChapter.status === 'split' ? 'Downloading…' : 'Splitting…'}
					{:else}
						<Download class="h-3.5 w-3.5" />
						{selectedChapter.status === 'split' ? 'Download PDF' : 'Split & Download'}
					{/if}
				</Button>
			</div>

			<!-- Page navigation -->
			{#if previewPageNumbers.length > 1}
				<div class="flex items-center justify-center gap-3 border-b bg-background/60 px-4 py-2">
					<button
						type="button"
						class={cn(
							'flex h-7 w-7 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-accent disabled:opacity-40',
							a11y.focusRing
						)}
						onclick={() => (previewPage = Math.max(0, previewPage - 1))}
						disabled={previewPage === 0}
						aria-label="Previous page"
					>
						<ChevronLeft class="h-4 w-4" />
					</button>
					<span class="text-xs text-muted-foreground">
						Page {currentPageNumber} of book &middot; {previewPage + 1}/{previewPageNumbers.length} in section
					</span>
					<button
						type="button"
						class={cn(
							'flex h-7 w-7 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-accent disabled:opacity-40',
							a11y.focusRing
						)}
						onclick={() => (previewPage = Math.min(previewPageNumbers.length - 1, previewPage + 1))}
						disabled={previewPage === previewPageNumbers.length - 1}
						aria-label="Next page"
					>
						<ChevronRight class="h-4 w-4" />
					</button>
				</div>
			{/if}

			<!-- Page image -->
			<div class="flex min-h-0 flex-1 items-start justify-center overflow-y-auto p-6">
				{#if currentPageNumber !== null}
					<img
						src={apiClient.getPageImageURL(bookId, currentPageNumber, 150)}
						alt="Page {currentPageNumber}"
						class="max-w-full rounded-lg shadow-lg"
						loading="lazy"
					/>
				{/if}
			</div>
		{/if}
	</div>
</div>
