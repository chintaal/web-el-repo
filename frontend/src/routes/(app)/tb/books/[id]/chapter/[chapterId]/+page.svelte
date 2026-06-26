<script lang="ts">
	/**
	 * Chapter workspace — /tb/books/[id]/chapter/[chapterId]
	 *
	 * Notion-like chapter workspace where users can:
	 * - View chapter details and page range
	 * - See and manage cards
	 * - Edit topic tree
	 * - Add notes
	 * - Trigger actions (ankify, regenerate)
	 * - Navigate between chapters (prev/next)
	 */
	import type { PageData } from './$types';
	import type { Card, Chapter, ChapterTreeNode } from '$lib/api/types';
	import { apiClient } from '$lib/api/client';
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import FileText from '@lucide/svelte/icons/file-text';
	import Layers from '@lucide/svelte/icons/layers';
	import Plus from '@lucide/svelte/icons/plus';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Edit3 from '@lucide/svelte/icons/edit-3';
	import Save from '@lucide/svelte/icons/save';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import Clock from '@lucide/svelte/icons/clock';
	import TreePine from '@lucide/svelte/icons/tree-pine';

	let { data } = $props<{ data: PageData }>();

	const fallbackChapter = {
		id: parseInt(data.chapterId ?? '-1', 10) || -1,
		title: 'Loading chapter...',
		start_page: 1,
		end_page: 1,
		page_count: 1,
		card_count: 0,
		level_label: 'Chapter',
		processing_status: 'pending',
		processing_error: null,
		notes: '',
		source: 'unknown',
		topic_tree_json: null
	} as unknown as Chapter;

	let chapter: Chapter = $state((data.chapter ?? fallbackChapter) as Chapter);
	let cards: Card[] = $state(data.cards ?? []);
	let bookId = $derived(data.bookId);
	let initialLoading = $state(!data.chapter);

	// Flatten the chapter tree for prev/next navigation
	function flattenTree(nodes: ChapterTreeNode[]): ChapterTreeNode[] {
		const flat: ChapterTreeNode[] = [];
		for (const node of nodes) {
			flat.push(node);
			if (node.children?.length) flat.push(...flattenTree(node.children));
		}
		return flat;
	}

	let flatChapters = $derived(flattenTree(data.tree ?? []));
	let currentIndex = $derived(flatChapters.findIndex(c => c.id === chapter.id));
	let prevChapter = $derived(currentIndex > 0 ? flatChapters[currentIndex - 1] : null);
	let nextChapter = $derived(currentIndex >= 0 && currentIndex < flatChapters.length - 1 ? flatChapters[currentIndex + 1] : null);

	// Editing states
	let editingTitle = $state(false);
	let editTitle = $state(chapter.title);
	let editingNotes = $state(false);
	let editNotes = $state(chapter.notes ?? '');
	let showNewCard = $state(false);
	let newCardName = $state('');
	let newCardFront = $state('');
	let newCardBack = $state('');

	// Processing status helpers
	const STATUS_CONFIG: Record<string, { label: string; color: string; icon: typeof CheckCircle2 }> = {
		pending: { label: 'Pending', color: 'bg-muted text-muted-foreground', icon: Clock },
		splitting: { label: 'Splitting', color: 'bg-warning/15 text-warning-foreground', icon: Loader2 },
		split: { label: 'Split', color: 'bg-primary/15 text-primary', icon: CheckCircle2 },
		extracting: { label: 'Extracting', color: 'bg-info/15 text-info', icon: Loader2 },
		ready: { label: 'Ready', color: 'bg-success/15 text-success', icon: CheckCircle2 },
		error: { label: 'Error', color: 'bg-destructive/15 text-destructive', icon: AlertTriangle },
	};

	let statusInfo = $derived(STATUS_CONFIG[chapter.processing_status] ?? STATUS_CONFIG.pending);
	let StatusIcon = $derived(statusInfo.icon);
	let isAnimatedStatus = $derived(chapter.processing_status === 'splitting' || chapter.processing_status === 'extracting');

	onMount(async () => {
		if (!data.chapter) {
			try {
				const [hydratedChapter, hydratedCards] = await Promise.all([
					apiClient.getChapter(chapter.id),
					apiClient.listChapterCards(chapter.id)
				]);
				chapter = hydratedChapter;
				cards = hydratedCards;
				editTitle = hydratedChapter.title;
				editNotes = hydratedChapter.notes ?? '';
			} catch (e: unknown) {
				toast.error(e instanceof Error ? e.message : 'Failed to load chapter');
			} finally {
				initialLoading = false;
			}
		}
	});

	async function saveTitle() {
		try {
			chapter = await apiClient.updateChapter(chapter.id, { title: editTitle });
			editingTitle = false;
			toast.success('Chapter title updated');
		} catch (e) {
			toast.error(e instanceof Error ? e.message : 'Failed to update title');
		}
	}

	async function saveNotes() {
		try {
			chapter = await apiClient.updateChapter(chapter.id, { notes: editNotes });
			editingNotes = false;
			toast.success('Notes saved');
		} catch (e) {
			toast.error(e instanceof Error ? e.message : 'Failed to save notes');
		}
	}

	async function createCard() {
		if (!newCardName.trim()) return;
		try {
			const card = await apiClient.createCard({
				book_id: bookId,
				chapter_id: chapter.id,
				card_name: newCardName.trim(),
				front: newCardFront || undefined,
				back: newCardBack || undefined,
				order: cards.length,
			});
			cards = [...cards, card];
			newCardName = '';
			newCardFront = '';
			newCardBack = '';
			showNewCard = false;
			chapter = await apiClient.getChapter(chapter.id);
			toast.success('Card created');
		} catch (e) {
			toast.error(e instanceof Error ? e.message : 'Failed to create card');
		}
	}

	async function deleteCard(cardId: number) {
		try {
			await apiClient.deleteCard(cardId);
			cards = cards.filter(c => c.id !== cardId);
			chapter = await apiClient.getChapter(chapter.id);
			toast.success('Card deleted');
		} catch (e) {
			toast.error(e instanceof Error ? e.message : 'Failed to delete card');
		}
	}

	function navigateToChapter(ch: ChapterTreeNode) {
		goto(`/tb/books/${bookId}/chapter/${ch.id}`);
	}
</script>

{#if initialLoading}
	<div class="flex min-h-[40vh] items-center justify-center p-6">
		<p class="text-sm text-muted-foreground">Loading chapter...</p>
	</div>
{:else}
<div class="flex flex-col gap-6 p-6">
	<!-- Header with navigation -->
	<div class="flex items-center gap-3">
		<button
			class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
			onclick={() => goto(`/tb/books/${bookId}`)}
			title="Back to book workspace"
		>
			<ArrowLeft class="h-4 w-4" />
		</button>

		<div class="min-w-0 flex-1">
			{#if editingTitle}
				<div class="flex items-center gap-2">
					<input
						type="text"
						bind:value={editTitle}
						class="flex-1 rounded-md border bg-background px-3 py-1.5 text-lg font-semibold"
						onkeydown={(e) => { if (e.key === 'Enter') saveTitle(); if (e.key === 'Escape') editingTitle = false; }}
					/>
					<Button size="sm" onclick={saveTitle}>
						<Save class="mr-1 h-3.5 w-3.5" />Save
					</Button>
				</div>
			{:else}
				<button
					class="group flex items-center gap-2 text-left"
					onclick={() => { editingTitle = true; editTitle = chapter.title; }}
				>
					<h1 class="text-xl font-semibold tracking-tight">{chapter.title}</h1>
					<Edit3 class="h-3.5 w-3.5 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100" />
				</button>
			{/if}
			<div class="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
				<span class="flex items-center gap-1">
					<BookOpen class="h-3.5 w-3.5" />
					Pages {chapter.start_page}–{chapter.end_page}
				</span>
				<span class="flex items-center gap-1">
					<Layers class="h-3.5 w-3.5" />
					{chapter.card_count} cards
				</span>
				<span class="rounded-full bg-muted px-2 py-0.5 text-xs capitalize">
					{chapter.level_label}
				</span>
				<span class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs {statusInfo.color}">
					<StatusIcon class="h-3 w-3 {isAnimatedStatus ? 'animate-spin' : ''}" />
					{statusInfo.label}
				</span>
			</div>
		</div>

		<!-- Prev / Next chapter navigation -->
		<div class="flex items-center gap-1">
			{#if prevChapter}
				<button
					class="flex h-8 items-center gap-1 rounded-lg px-2 text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
					onclick={() => navigateToChapter(prevChapter!)}
					title="Previous: {prevChapter.title}"
				>
					<ChevronLeft class="h-3.5 w-3.5" />
					<span class="hidden sm:inline max-w-24 truncate">{prevChapter.title}</span>
				</button>
			{/if}
			{#if nextChapter}
				<button
					class="flex h-8 items-center gap-1 rounded-lg px-2 text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
					onclick={() => navigateToChapter(nextChapter!)}
					title="Next: {nextChapter.title}"
				>
					<span class="hidden sm:inline max-w-24 truncate">{nextChapter.title}</span>
					<ChevronRight class="h-3.5 w-3.5" />
				</button>
			{/if}
		</div>
	</div>

	{#if chapter.processing_error}
		<div class="flex items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/10 p-4 text-sm">
			<AlertTriangle class="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
			<div>
				<p class="font-medium text-destructive">Processing Error</p>
				<p class="mt-0.5 text-destructive/80">{chapter.processing_error}</p>
			</div>
		</div>
	{/if}

	<!-- Main content area: 3-column layout on larger screens -->
	<div class="grid gap-6 lg:grid-cols-[240px_1fr_240px]">
		<!-- Left: Topic tree -->
		<aside class="rounded-xl border bg-card p-4">
			<h3 class="mb-3 flex items-center gap-2 text-sm font-medium text-muted-foreground">
				<TreePine class="h-3.5 w-3.5" />
				Topic Tree
			</h3>
			{#if chapter.topic_tree_json}
				{@render topicTreeView(chapter.topic_tree_json)}
			{:else}
				<p class="text-sm text-muted-foreground/60">No topic tree yet. Topics will appear here once defined.</p>
			{/if}
		</aside>

		<!-- Center: Cards + Notes -->
		<main class="space-y-6">
			<!-- Cards section -->
			<section>
				<div class="mb-3 flex items-center justify-between">
					<h2 class="text-lg font-semibold">Cards</h2>
					<Button size="sm" variant="outline" onclick={() => (showNewCard = !showNewCard)}>
						<Plus class="mr-1 h-3.5 w-3.5" />{showNewCard ? 'Cancel' : 'New Card'}
					</Button>
				</div>

				{#if showNewCard}
					<div class="mb-4 rounded-xl border bg-card p-4 space-y-3">
						<input
							type="text"
							bind:value={newCardName}
							placeholder="Card name..."
							class="w-full rounded-md border bg-background px-3 py-2 text-sm"
						/>
						<div class="grid gap-3 sm:grid-cols-2">
							<div>
								<span class="mb-1 block text-xs font-medium text-muted-foreground">Front</span>
								<textarea
									bind:value={newCardFront}
									placeholder="Question or front side..."
									rows={3}
									class="w-full rounded-md border bg-background px-3 py-2 text-sm"
								></textarea>
							</div>
							<div>
								<span class="mb-1 block text-xs font-medium text-muted-foreground">Back</span>
								<textarea
									bind:value={newCardBack}
									placeholder="Answer or back side..."
									rows={3}
									class="w-full rounded-md border bg-background px-3 py-2 text-sm"
								></textarea>
							</div>
						</div>
						<Button size="sm" onclick={createCard} disabled={!newCardName.trim()}>Create Card</Button>
					</div>
				{/if}

				{#if cards.length === 0}
					<div class="rounded-xl border border-dashed bg-muted/30 p-8 text-center">
						<FileText class="mx-auto mb-2 h-8 w-8 text-muted-foreground/50" />
						<p class="text-sm text-muted-foreground">No cards yet</p>
						<p class="text-xs text-muted-foreground/60">Create cards manually or use auto-generation from the book workspace.</p>
					</div>
				{:else}
					<div class="space-y-2">
						{#each cards as card (card.id)}
							<div class="group rounded-xl border bg-card p-4 transition-colors hover:bg-accent/30">
								<div class="flex items-start justify-between">
									<div class="min-w-0 flex-1">
										<h4 class="font-medium">{card.card_name}</h4>
										{#if card.front}
											<p class="mt-1 text-sm text-muted-foreground line-clamp-2">{card.front}</p>
										{/if}
										<div class="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
											<span class="rounded-full bg-muted px-2 py-0.5">{card.card_type}</span>
											{#if card.topic_key}
												<span class="rounded-full bg-primary/10 px-2 py-0.5 text-primary">topic-linked</span>
											{/if}
											{#if card.source_reference}
												<span>{card.source_reference}</span>
											{/if}
											{#if card.difficulty != null}
												<span>Difficulty: {(card.difficulty * 100).toFixed(0)}%</span>
											{/if}
										</div>
									</div>
									<button
										class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-muted-foreground opacity-0 transition-all hover:bg-destructive/10 hover:text-destructive group-hover:opacity-100"
										onclick={() => deleteCard(card.id)}
									>
										<Trash2 class="h-3.5 w-3.5" />
									</button>
								</div>
							</div>
						{/each}
					</div>
				{/if}
			</section>

			<!-- Notes section -->
			<section>
				<div class="mb-3 flex items-center justify-between">
					<h2 class="text-lg font-semibold">Notes</h2>
					{#if editingNotes}
						<Button size="sm" onclick={saveNotes}>
							<Save class="mr-1 h-3.5 w-3.5" />Save
						</Button>
					{:else}
						<Button size="sm" variant="outline" onclick={() => { editingNotes = true; editNotes = chapter.notes ?? ''; }}>
							<Edit3 class="mr-1 h-3.5 w-3.5" />Edit
						</Button>
					{/if}
				</div>
				{#if editingNotes}
					<textarea
						bind:value={editNotes}
						rows={6}
						class="w-full rounded-xl border bg-background px-4 py-3 text-sm"
						placeholder="Add notes about this chapter..."
					></textarea>
				{:else if chapter.notes}
					<div class="rounded-xl border bg-card p-4 text-sm whitespace-pre-wrap">{chapter.notes}</div>
				{:else}
					<div class="rounded-xl border border-dashed bg-muted/30 p-6 text-center">
						<p class="text-sm text-muted-foreground/60">No notes yet. Click edit to add chapter notes.</p>
					</div>
				{/if}
			</section>
		</main>

		<!-- Right: Actions + Details -->
		<aside class="space-y-4 rounded-xl border bg-card p-4">
			<h3 class="text-sm font-medium text-muted-foreground">Actions</h3>
			<div class="space-y-2">
				<Button variant="outline" class="w-full justify-start" size="sm" disabled>
					<Layers class="mr-2 h-3.5 w-3.5" />Ankify Chapter
				</Button>
				<Button variant="outline" class="w-full justify-start" size="sm" disabled>
					<FileText class="mr-2 h-3.5 w-3.5" />OCR Extract
				</Button>
				<Button variant="outline" class="w-full justify-start" size="sm" disabled>
					<Layers class="mr-2 h-3.5 w-3.5" />Regenerate Cards
				</Button>
			</div>

			<div class="border-t pt-4">
				<h3 class="mb-2 text-sm font-medium text-muted-foreground">Details</h3>
				<dl class="space-y-1.5 text-xs">
					<div class="flex justify-between">
						<dt class="text-muted-foreground">Chapter ID</dt>
						<dd class="font-mono">{chapter.id}</dd>
					</div>
					<div class="flex justify-between">
						<dt class="text-muted-foreground">Pages</dt>
						<dd>{chapter.start_page}–{chapter.end_page} ({chapter.page_count}p)</dd>
					</div>
					<div class="flex justify-between">
						<dt class="text-muted-foreground">Source</dt>
						<dd class="capitalize">{chapter.source}</dd>
					</div>
					<div class="flex justify-between">
						<dt class="text-muted-foreground">Confidence</dt>
						<dd>{(chapter.confidence * 100).toFixed(0)}%</dd>
					</div>
					<div class="flex justify-between">
						<dt class="text-muted-foreground">Status</dt>
						<dd class="capitalize">{chapter.processing_status}</dd>
					</div>
					{#if chapter.slug}
						<div class="flex justify-between">
							<dt class="text-muted-foreground">Slug</dt>
							<dd class="font-mono text-[10px]">{chapter.slug}</dd>
						</div>
					{/if}
					{#if chapter.split_file_path}
						<div class="flex justify-between">
							<dt class="text-muted-foreground">Split PDF</dt>
							<dd class="text-success">Available</dd>
						</div>
					{/if}
					{#if chapter.markdown_path}
						<div class="flex justify-between">
							<dt class="text-muted-foreground">Markdown</dt>
							<dd class="text-success">Available</dd>
						</div>
					{/if}
				</dl>
			</div>
		</aside>
	</div>
</div>
{/if}

{#snippet topicTreeView(tree: any)}
	{#if Array.isArray(tree)}
		<ul class="space-y-1">
			{#each tree as node}
				{@render topicNodeView(node, 0)}
			{/each}
		</ul>
	{:else if typeof tree === 'object' && tree !== null}
		{@render topicNodeView(tree, 0)}
	{:else}
		<pre class="rounded-lg bg-muted p-3 text-xs overflow-auto max-h-64">{JSON.stringify(tree, null, 2)}</pre>
	{/if}
{/snippet}

{#snippet topicNodeView(node: any, depth: number)}
	<li class="text-xs" style="padding-left: {depth * 12}px">
		<div class="flex items-center gap-1.5 rounded-md px-2 py-1 hover:bg-accent/50">
			<span class="h-1.5 w-1.5 shrink-0 rounded-full bg-primary/40"></span>
			<span class="truncate">{node.title ?? node.name ?? node.key ?? 'Node'}</span>
			{#if node.key}
				<span class="ml-auto font-mono text-[9px] text-muted-foreground/50">{node.key.slice(0, 8)}</span>
			{/if}
		</div>
		{#if node.children?.length}
			<ul class="space-y-0.5">
				{#each node.children as child}
					{@render topicNodeView(child, depth + 1)}
				{/each}
			</ul>
		{/if}
	</li>
{/snippet}
