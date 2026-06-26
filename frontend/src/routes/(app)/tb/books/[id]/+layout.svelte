<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { onMount } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import { workspace } from '$lib/tb/stores/bookWorkspace';
	import { toast } from '$lib/stores/toast';
	import BookChapterSidebar from '$lib/tb/components/BookChapterSidebar.svelte';
	import ChapterManagerModal from '$lib/tb/components/ChapterManagerModal.svelte';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as AlertDialog from '$lib/components/ui/alert-dialog/index.js';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Layers from '@lucide/svelte/icons/layers';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import Zap from '@lucide/svelte/icons/zap';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import MoreHorizontal from '@lucide/svelte/icons/more-horizontal';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import Package from '@lucide/svelte/icons/package';
	import Files from '@lucide/svelte/icons/files';
	import Network from '@lucide/svelte/icons/network';
	import type { LayoutData } from './$types';

	let { data, children } = $props<{ data: LayoutData; children: any }>();

	let showChapterManager = $state(false);
	let deleteBookOpen = $state(false);
	let deletingBook = $state(false);
	let hydratingWorkspace = $state(false);

	// Initialize workspace once from layout data. Idempotent per book.
	$effect(() => {
		if (data.book) {
			workspace.init(data.book, data.tree ?? [], data.stats ?? null, data.cuts ?? []);
		}
	});

	let bookId = $derived(data.bookId);

	// For host-run frontend dev, SSR may intentionally skip protected fetches.
	// Hydrate on the client where Supabase auth token is available.
	onMount(async () => {
		if (data.book || hydratingWorkspace) return;
		hydratingWorkspace = true;
		try {
			const [book, cuts, tree, stats] = await Promise.all([
				apiClient.getBook(bookId),
				apiClient.listCuts(bookId),
				apiClient.getChapterTree(bookId).catch(() => []),
				apiClient.getChapterStats(bookId).catch(() => null),
			]);
			workspace.init(book, tree ?? [], stats ?? null, cuts ?? []);
		} catch (err) {
			const msg = err instanceof Error ? err.message : 'Failed to load book workspace';
			toast.error(msg);
			goto('/', { replaceState: true });
		} finally {
			hydratingWorkspace = false;
		}
	});

	// Determine active sub-view from current path for nav highlighting
	let currentPath = $derived($page.url.pathname);
	let activeView = $derived.by(() => {
		if (currentPath.includes('/chapter-splitter')) return 'splitter';
		if (currentPath.includes('/splits')) return 'splits';
		if (currentPath.includes('/auto-cutter')) return 'auto-cutter';
		if (currentPath.includes('/pdf-cutter')) return 'pdf-cutter';
		if (currentPath.includes('/anki-builder')) return 'anki-builder';
		if (currentPath.includes('/ankify')) return 'ankify';
		if (currentPath.includes('/tree')) return 'tree';
		return 'dashboard';
	});

	async function confirmDeleteBook() {
		if (deletingBook) return;
		deletingBook = true;
		try {
			await apiClient.deleteBook(bookId);
			toast.success('Book deleted');
			deleteBookOpen = false;
			await goto('/');
		} catch (error) {
			toast.error(error instanceof Error ? error.message : 'Failed to delete book');
		} finally {
			deletingBook = false;
		}
	}
</script>

<div class="flex min-h-screen">
	<!-- Universal book chapter sidebar -->
	<BookChapterSidebar onOpenManager={() => (showChapterManager = true)} />

	<!-- Chapter manager modal -->
	<ChapterManagerModal
		open={showChapterManager}
		onClose={() => {
			showChapterManager = false;
		}}
	/>

	<!-- Main workspace pane -->
	<div class="min-w-0 flex-1">
		<!-- Sticky header shared across all book sub-views -->
		<header class="shell-header sticky top-0 z-20">
			<!-- Top bar: book title + actions -->
			<div class="flex items-center gap-3 px-5 py-2.5">
				<button
					class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
					onclick={() => goto('/')}
				>
					<ArrowLeft class="h-4 w-4" />
				</button>
				<div class="min-w-0 flex-1">
					<h1 class="truncate text-[15px] font-semibold tracking-tight">
						{$workspace.book?.title ?? 'Book'}
					</h1>
					{#if $workspace.book?.author}
						<p class="truncate text-xs text-muted-foreground">{$workspace.book.author}</p>
					{/if}
				</div>

				<!-- Utility actions -->
				<div class="flex items-center gap-1">
					<button
						class="flex h-8 w-8 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
						onclick={() => workspace.refresh(bookId)}
						title="Refresh"
					>
						<RefreshCw class="h-3.5 w-3.5" />
					</button>

					<!-- More menu -->
					<details class="relative">
						<summary class="flex h-8 w-8 list-none items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground cursor-pointer">
							<MoreHorizontal class="h-3.5 w-3.5" />
						</summary>
						<div class="absolute right-0 top-full z-30 mt-1.5 min-w-52 rounded-xl border bg-popover p-1.5 text-popover-foreground shadow-lg">
							<button
								class="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-accent"
								onclick={() => goto(`/tb/pdf-cutter/${bookId}`)}
							>
								<ExternalLink class="h-3.5 w-3.5 text-muted-foreground" />Standalone Manual Cutter
							</button>
							<button
								class="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-accent"
								onclick={() => goto(`/tb/auto-cutter/${bookId}`)}
							>
								<ExternalLink class="h-3.5 w-3.5 text-muted-foreground" />Advanced Auto-Cutter
							</button>
							<button
								class="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-accent"
								onclick={() => goto(`/tb/ankify/${bookId}`)}
							>
								<Layers class="h-3.5 w-3.5 text-muted-foreground" />Legacy Ankify View
							</button>
							<button
								class="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-accent"
								onclick={() => { showChapterManager = true; }}
							>
								<BookOpen class="h-3.5 w-3.5 text-muted-foreground" />Chapter Manager
							</button>
							<div class="my-1 h-px bg-border"></div>
							<button
								class="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm text-destructive transition-colors hover:bg-destructive/10"
								onclick={() => (deleteBookOpen = true)}
							>
								<Trash2 class="h-3.5 w-3.5" />Delete Book
							</button>
						</div>
					</details>
				</div>
			</div>

			<!-- Navigation pills -->
			<nav class="flex items-center gap-1 px-5 pb-2">
				<button class="nav-pill" data-active={activeView === 'dashboard'} onclick={() => goto(`/tb/books/${bookId}`)}>
					<BookOpen class="h-3.5 w-3.5" />Pipeline
				</button>
				<button class="nav-pill" data-active={activeView === 'splitter'} onclick={() => goto(`/tb/books/${bookId}/chapter-splitter`)}>
					<Scissors class="h-3.5 w-3.5" />Splitter
				</button>
				<button class="nav-pill" data-active={activeView === 'splits'} onclick={() => goto(`/tb/books/${bookId}/splits`)}>
					<Files class="h-3.5 w-3.5" />Splits
				</button>
				<button class="nav-pill" data-active={activeView === 'pdf-cutter'} onclick={() => goto(`/tb/books/${bookId}/pdf-cutter`)}>
					<Scissors class="h-3.5 w-3.5" />Manual
				</button>
				<button class="nav-pill" data-active={activeView === 'auto-cutter'} onclick={() => goto(`/tb/books/${bookId}/auto-cutter`)}>
					<Zap class="h-3.5 w-3.5" />Auto-Cut
				</button>
				<button class="nav-pill" data-active={activeView === 'tree'} onclick={() => goto(`/tb/books/${bookId}/tree`)}>
					<Network class="h-3.5 w-3.5" />Tree Cutter
				</button>
				<button class="nav-pill" data-active={activeView === 'anki-builder'} onclick={() => goto(`/tb/books/${bookId}/anki-builder`)}>
					<Package class="h-3.5 w-3.5" />Export
				</button>
			</nav>
		</header>

		<!-- Sub-view content -->
		{@render children()}
	</div>
</div>

<AlertDialog.Root open={deleteBookOpen} onOpenChange={(open) => (deleteBookOpen = open)}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete book?</AlertDialog.Title>
			<AlertDialog.Description>
				This permanently deletes {$workspace.book?.title ?? 'this book'} and its generated data. This action cannot be undone.
			</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel disabled={deletingBook}>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action
				class="bg-destructive text-destructive-foreground hover:bg-destructive/90"
				onclick={confirmDeleteBook}
				disabled={deletingBook}
			>
				{deletingBook ? 'Deleting…' : 'Delete'}
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
