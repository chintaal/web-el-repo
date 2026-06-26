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
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import MoreHorizontal from '@lucide/svelte/icons/more-horizontal';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Files from '@lucide/svelte/icons/files';
	import Network from '@lucide/svelte/icons/network';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Zap from '@lucide/svelte/icons/zap';
	import Package from '@lucide/svelte/icons/package';
	import TextbookWorkspaceStepper, {
		type WorkspaceStepId
	} from '$lib/tb/components/TextbookWorkspaceStepper.svelte';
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
			goto('/library', { replaceState: true });
		} finally {
			hydratingWorkspace = false;
		}
	});

	let currentPath = $derived($page.url.pathname);
	let activeStep = $derived.by((): WorkspaceStepId => {
		if (currentPath.includes('/chapter-splitter')) return 'structure';
		if (currentPath.includes('/manual-cutter')) return 'manual-cut';
		if (currentPath.includes('/pdf-cutter')) return 'manual-cut';
		if (currentPath.includes('/auto-cutter')) return 'auto-cut';
		if (currentPath.includes('/anki-builder') || currentPath.includes('/ankify')) return 'ankify';
		return 'pipeline';
	});
	let showSecondaryNav = $derived(
		currentPath.includes('/splits') || currentPath.includes('/tree') || currentPath.includes('/chapter/')
	);

	async function confirmDeleteBook() {
		if (deletingBook) return;
		deletingBook = true;
		try {
			await apiClient.deleteBook(bookId);
			toast.success('Book deleted');
			deleteBookOpen = false;
			await goto('/library');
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

			<!-- Guided pipeline stepper -->
			<div class="px-5 pb-3">
				<TextbookWorkspaceStepper {bookId} activeStep={activeStep} />
			</div>

			<!-- Secondary utilities -->
			<nav class="flex flex-wrap items-center gap-1 border-t border-border/50 px-5 py-1.5">
				<span class="mr-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground/60">Tools</span>
				<button class="nav-pill text-xs" onclick={() => goto(`/tb/manual-cutter/${bookId}`)}>
					<Scissors class="h-3 w-3" />Manual Cutter
				</button>
				<button class="nav-pill text-xs" onclick={() => goto(`/tb/books/${bookId}/pdf-cutter`)}>
					<Scissors class="h-3 w-3" />PDF Cutter
				</button>
				<button class="nav-pill text-xs" onclick={() => goto(`/tb/books/${bookId}/auto-cutter`)}>
					<Zap class="h-3 w-3" />Auto-Cutter
				</button>
				<button class="nav-pill text-xs" onclick={() => goto(`/tb/books/${bookId}/ankify`)}>
					<Package class="h-3 w-3" />Cut Editor
				</button>
				<button class="nav-pill text-xs" onclick={() => goto(`/tb/books/${bookId}/splits`)}>
					<Files class="h-3 w-3" />Splits
				</button>
				<button class="nav-pill text-xs" onclick={() => goto(`/tb/books/${bookId}/tree`)}>
					<Network class="h-3 w-3" />Tree
				</button>
				{#if showSecondaryNav}
					<button class="nav-pill text-xs ml-auto" onclick={() => goto(`/tb/books/${bookId}`)}>
						<BookOpen class="h-3 w-3" />Back to pipeline
					</button>
				{/if}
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
