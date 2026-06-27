<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { onMount } from 'svelte';
	import type { Component } from 'svelte';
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
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import PanelLeft from '@lucide/svelte/icons/panel-left';
	import TextbookWorkspaceStepper, {
		type WorkspaceStepId
	} from '$lib/tb/components/TextbookWorkspaceStepper.svelte';
	import type { LayoutData } from './$types';

	let { data, children } = $props<{ data: LayoutData; children: any }>();

	let showChapterManager = $state(false);
	let deleteBookOpen = $state(false);
	let deletingBook = $state(false);
	let hydratingWorkspace = $state(false);
	let chapterSidebarOpen = $state(false);

	interface ToolNavItem {
		id: string;
		label: string;
		icon: Component;
		href: string;
		match: (pathname: string) => boolean;
		badge?: string;
	}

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
		if (currentPath.includes('/studio')) return 'manual-cut';
		if (currentPath.includes('/chapter-splitter')) return 'structure';
		if (currentPath.includes('/manual-cutter')) return 'manual-cut';
		if (currentPath.includes('/pdf-cutter')) return 'manual-cut';
		if (currentPath.includes('/auto-cutter')) return 'auto-cut';
		if (currentPath.includes('/anki-builder') || currentPath.includes('/ankify')) return 'ankify';
		return 'pipeline';
	});
	let isStudioRoute = $derived(currentPath.includes('/studio'));
	let showSecondaryNav = $derived(
		currentPath.includes('/splits') ||
			currentPath.includes('/tree') ||
			currentPath.includes('/chapter/')
	);

	let toolNavItems = $derived.by((): ToolNavItem[] => [
		{
			id: 'studio',
			label: 'Studio',
			icon: Sparkles,
			href: `/tb/books/${bookId}/studio`,
			match: (p) => p.includes('/studio'),
			badge: 'new'
		},
		{
			id: 'manual-cutter',
			label: 'Manual Cutter',
			icon: Scissors,
			href: `/tb/manual-cutter/${bookId}`,
			match: (p) => p.includes('/manual-cutter/')
		},
		{
			id: 'pdf-cutter',
			label: 'PDF Cutter',
			icon: Scissors,
			href: `/tb/books/${bookId}/pdf-cutter`,
			match: (p) => p.includes('/pdf-cutter')
		},
		{
			id: 'auto-cutter',
			label: 'Auto-Cutter',
			icon: Zap,
			href: `/tb/books/${bookId}/auto-cutter`,
			match: (p) => p.includes('/auto-cutter')
		},
		{
			id: 'cut-editor',
			label: 'Cut Editor',
			icon: Package,
			href: `/tb/books/${bookId}/ankify`,
			match: (p) => p.includes('/ankify') || p.includes('/anki-builder')
		},
		{
			id: 'splits',
			label: 'Splits',
			icon: Files,
			href: `/tb/books/${bookId}/splits`,
			match: (p) => p.includes('/splits')
		},
		{
			id: 'tree',
			label: 'Tree',
			icon: Network,
			href: `/tb/books/${bookId}/tree`,
			match: (p) => p.includes('/tree')
		}
	]);

	// Close mobile chapter drawer on route change.
	$effect(() => {
		currentPath;
		chapterSidebarOpen = false;
	});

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

<div class="flex min-h-full min-w-0">
	<BookChapterSidebar
		open={chapterSidebarOpen}
		onOpenChange={(open) => (chapterSidebarOpen = open)}
		onOpenManager={() => (showChapterManager = true)}
	/>

	<ChapterManagerModal
		open={showChapterManager}
		onClose={() => {
			showChapterManager = false;
		}}
	/>

	<div
		class="min-w-0 flex-1 [--book-workspace-header:10.5rem] {isStudioRoute
			? '[--book-workspace-header:7.5rem]'
			: ''}"
	>
		<header class="shell-header sticky top-0 z-20">
			<div class="flex items-center gap-2 px-4 py-2.5 sm:px-5">
				<Button
					variant="ghost"
					size="icon"
					class="size-8 shrink-0 lg:hidden"
					onclick={() => (chapterSidebarOpen = true)}
					aria-label="Open chapter sidebar"
				>
					<PanelLeft class="size-4" />
				</Button>

				<div class="min-w-0 flex-1">
					<h1 class="truncate text-[15px] font-semibold tracking-tight">
						{$workspace.book?.title ?? 'Book'}
					</h1>
					{#if $workspace.book?.author}
						<p class="truncate text-xs text-muted-foreground">{$workspace.book.author}</p>
					{/if}
				</div>

				<div class="flex items-center gap-1">
					<button
						type="button"
						class="flex h-8 w-8 items-center justify-center rounded-lg text-muted-foreground transition-colors duration-150 hover:bg-accent hover:text-foreground"
						onclick={() => workspace.refresh(bookId)}
						title="Refresh"
					>
						<RefreshCw class="h-3.5 w-3.5" />
					</button>

					<details class="relative">
						<summary
							class="flex h-8 w-8 list-none cursor-pointer items-center justify-center rounded-lg text-muted-foreground transition-colors duration-150 hover:bg-accent hover:text-foreground"
						>
							<MoreHorizontal class="h-3.5 w-3.5" />
						</summary>
						<div
							class="absolute right-0 top-full z-30 mt-1.5 min-w-52 rounded-xl border bg-popover p-1.5 text-popover-foreground shadow-lg"
						>
							<button
								type="button"
								class="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors duration-150 hover:bg-accent"
								onclick={() => {
									showChapterManager = true;
								}}
							>
								<BookOpen class="h-3.5 w-3.5 text-muted-foreground" />Chapter Manager
							</button>
							<div class="my-1 h-px bg-border"></div>
							<button
								type="button"
								class="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm text-destructive transition-colors duration-150 hover:bg-destructive/10"
								onclick={() => (deleteBookOpen = true)}
							>
								<Trash2 class="h-3.5 w-3.5" />Delete Book
							</button>
						</div>
					</details>
				</div>
			</div>

			{#if !isStudioRoute}
				<div class="px-4 pb-3 sm:px-5">
					<TextbookWorkspaceStepper {bookId} activeStep={activeStep} />
				</div>
			{/if}

			<nav
				class="nav-scroll flex flex-wrap items-center gap-1 border-t border-border/50 px-4 py-2 sm:px-5"
				aria-label="Book tools"
			>
				<span class="mr-1 shrink-0 text-[10px] font-medium uppercase tracking-wide text-muted-foreground/60"
					>Tools</span
				>
				{#each toolNavItems as item (item.id)}
					{@const Icon = item.icon}
					<button
						type="button"
						class="nav-pill text-xs"
						data-active={item.match(currentPath)}
						onclick={() => goto(item.href)}
					>
						<Icon class="h-3 w-3" />
						{item.label}
						{#if item.badge}
							<span class="nav-pill-badge">{item.badge}</span>
						{/if}
					</button>
				{/each}
				{#if showSecondaryNav}
					<button
						type="button"
						class="nav-pill ml-auto text-xs"
						onclick={() => goto(`/tb/books/${bookId}`)}
					>
						<BookOpen class="h-3 w-3" />Back to pipeline
					</button>
				{/if}
			</nav>
		</header>

		{@render children()}
	</div>
</div>

<AlertDialog.Root open={deleteBookOpen} onOpenChange={(open) => (deleteBookOpen = open)}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete book?</AlertDialog.Title>
			<AlertDialog.Description>
				This permanently deletes {$workspace.book?.title ?? 'this book'} and its generated data. This
				action cannot be undone.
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
