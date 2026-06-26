<script lang="ts">
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import type { Topic, Book } from '$lib/api/client';
	import {
		currentAreaId,
		currentTopicId,
		sidebarExpandedAreas,
		loadAreas
	} from '$lib/stores/library';
	import { toast } from '$lib/stores/toast';
	import UploadZone from '$lib/tb/components/UploadZone.svelte';
	import * as Breadcrumb from '$lib/components/ui/breadcrumb/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import * as AlertDialog from '$lib/components/ui/alert-dialog/index.js';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import { Empty, EmptyHeader, EmptyTitle, EmptyDescription } from '$lib/components/ui/empty/index.js';
	import { formatFileSize } from '$lib/utils.js';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import LayoutList from '@lucide/svelte/icons/layout-list';
	import Layers from '@lucide/svelte/icons/layers';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Zap from '@lucide/svelte/icons/zap';
	import FileText from '@lucide/svelte/icons/file-text';

	// Route-local state model:
	// - `topicId` is derived from the URL and determines what this page loads.
	// - `topic` and `areaName` are hydrated from API responses and reflect server data.
	// - edit / dialog flags are transient UI state and intentionally local to this route.
	let topicId = $derived(Number($page.params.id));
	let topic = $state<Topic | null>(null);
	let loading = $state(true);
	let areaName = $state('');

	let editingName = $state(false);
	let editName = $state('');
	let editingBook = $state<number | null>(null);
	let editBookTitle = $state('');
	let deleteTopicOpen = $state(false);
	let deleteBookId = $state<number | null>(null);

	// First-page hydration.
	// Further refreshes are triggered by the route-id effect below.
	onMount(async () => {
		await load();
	});

	// Keep sidebar selection synchronized with the route topic id.
	// This supports direct deep-links and browser history navigation.
	$effect(() => {
		if (topicId) {
			currentTopicId.set(topicId);
			load();
		}
	});

	// Loads topic data and related area metadata used by breadcrumb/navigation state.
	// The nested area request is best-effort: the topic page still works if area lookup fails.
	async function load() {
		loading = true;
		try {
			topic = await apiClient.getTopic(topicId);
			editName = topic.name;
			currentAreaId.set(topic.area_id);
			sidebarExpandedAreas.update((s) => {
				s.add(topic!.area_id);
				return new Set(s);
			});
			try {
				const area = await apiClient.getArea(topic.area_id);
				areaName = area.name;
			} catch {
				areaName = '';
			}
		} catch (e) {
			console.error(e);
		} finally {
			loading = false;
		}
	}

	// Renames the current topic and refreshes both local data and shared sidebar data.
	// `loadAreas()` is required so topic names stay consistent in navigation panels.
	async function renameTopic() {
		const name = editName.trim();
		if (!name) return;
		try {
			await apiClient.updateTopic(topicId, { name });
			editingName = false;
			await load();
			await loadAreas({ force: true });
			toast.success('Topic renamed');
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to rename');
		}
	}

	// Finalizes topic deletion from confirmation dialog.
	// After deletion we navigate to the parent area when possible; otherwise fallback home.
	async function confirmDeleteTopic() {
		try {
			const areaId = topic?.area_id;
			await apiClient.deleteTopic(topicId);
			await loadAreas({ force: true });
			if (areaId) goto(`/library/area/${areaId}`);
			else goto('/library');
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to delete');
		} finally {
			deleteTopicOpen = false;
		}
	}

	// Renames a single book card in-place.
	// We refresh topic data after the mutation so cards reflect canonical API state.
	async function renameBook(bookId: number) {
		const title = editBookTitle.trim();
		if (!title) return;
		try {
			await apiClient.updateBook(bookId, { title });
			editingBook = null;
			await load();
			toast.success('Book renamed');
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to rename');
		}
	}

	// Deletes the selected book from confirmation dialog.
	// `deleteBookId` is cleared first to close dialog immediately and avoid stale UI state.
	async function confirmDeleteBook() {
		if (deleteBookId === null) return;
		const id = deleteBookId;
		deleteBookId = null;
		try {
			await apiClient.deleteBook(id);
			await load();
			await loadAreas({ force: true });
			toast.success('Book deleted');
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to delete');
		}
	}


</script>

{#if loading}
	<!-- Loading skeleton mirrors final layout to reduce content jump on hydration -->
	<div class="mx-auto max-w-3xl px-6 py-12">
		<Skeleton class="mb-4 h-6 w-64" />
		<Skeleton class="mb-6 h-28 w-full rounded-lg" />
		<Skeleton class="mb-6 h-24 w-full rounded-lg" />
		<div class="grid gap-3 sm:grid-cols-2">
			{#each [1, 2, 3, 4] as _, i (i)}
				<Skeleton class="h-32 rounded-lg" />
			{/each}
		</div>
	</div>
{:else if topic}
	<div class="mx-auto max-w-3xl px-6 py-8 pb-16">
		<!-- Breadcrumb includes parent area when available for quick back-navigation -->
		<Breadcrumb.Root class="mb-6">
			<Breadcrumb.List>
				<Breadcrumb.Item>
					<Breadcrumb.Link href="/library">Library</Breadcrumb.Link>
				</Breadcrumb.Item>
				<Breadcrumb.Separator />
				{#if topic.area_id}
					<Breadcrumb.Item>
						<Breadcrumb.Link href="/library/area/{topic.area_id}">{areaName || 'Area'}</Breadcrumb.Link>
					</Breadcrumb.Item>
					<Breadcrumb.Separator />
				{/if}
				<Breadcrumb.Page>{topic.name}</Breadcrumb.Page>
			</Breadcrumb.List>
		</Breadcrumb.Root>

		<!-- Topic identity card: icon, title, description, quick rename/delete actions -->
		<Card.Root class="mb-6">
			<Card.Header class="flex flex-row items-start justify-between space-y-0">
				<div class="flex gap-4">
					<span class="text-4xl leading-none">{topic.icon || '📄'}</span>
					<div class="space-y-1">
						{#if editingName}
							<Input
								class="h-8 text-lg font-semibold"
								bind:value={editName}
								onkeydown={(e) => {
									if (e.key === 'Enter') renameTopic();
									if (e.key === 'Escape') editingName = false;
								}}
								onblur={renameTopic}
							/>
						{:else}
						<Card.Title class="cursor-default" style="font-family: var(--font-display)" ondblclick={() => (editingName = true)}>
							{topic.name}
						</Card.Title>
						{/if}
						{#if topic.description}
							<Card.Description>{topic.description}</Card.Description>
						{/if}
						<Badge variant="secondary" class="text-xs">{(topic.books ?? []).length} books</Badge>
					</div>
				</div>
				<div class="flex gap-1">
					<Button variant="outline" size="icon" title="Rename" onclick={() => (editingName = true)}>
						<Pencil class="size-4" />
					</Button>
					<Button variant="outline" size="icon" class="text-destructive hover:text-destructive" title="Delete topic" onclick={() => (deleteTopicOpen = true)}>
						<Trash2 class="size-4" />
					</Button>
				</div>
			</Card.Header>
		</Card.Root>

		<!-- Upload surface adds new books directly into the current topic -->
		<div class="mb-6">
			<UploadZone topicId={topicId} />
		</div>

		<!-- Book grid: each card supports inline rename, deep links, and delete -->
		<div class="grid gap-4 sm:grid-cols-2">
			{#each (topic.books ?? []) as book (book.id)}
				<Card.Root class="overflow-hidden hover:-translate-y-0.5 hover:shadow-lg transition-all duration-200">
					<Card.Header class="flex flex-row items-start gap-3 space-y-0 pb-2">
						<div class="flex size-11 shrink-0 items-center justify-center rounded-lg bg-linear-to-br from-primary/15 to-info/10 text-primary">
							<FileText class="size-5" />
						</div>
						<div class="min-w-0 flex-1">
							{#if editingBook === book.id}
								<Input
									class="h-8 font-semibold"
									bind:value={editBookTitle}
									onkeydown={(e) => {
										if (e.key === 'Enter') renameBook(book.id);
										if (e.key === 'Escape') editingBook = null;
									}}
									onblur={() => renameBook(book.id)}
								/>
							{:else}
								<Card.Title class="line-clamp-1 text-base" style="font-family: var(--font-display)" ondblclick={() => { editingBook = book.id; editBookTitle = book.title; }}>
									{book.title}
								</Card.Title>
							{/if}
							{#if book.author}
								<Card.Description class="text-xs">by {book.author}</Card.Description>
							{/if}
							<p class="text-xs text-muted-foreground">{book.total_pages} pages · {formatFileSize(book.file_size)}</p>
						</div>
					</Card.Header>
					<Card.Footer class="flex flex-wrap gap-2 border-t border-border py-3">
						<Button size="sm" variant="default" onclick={() => goto(`/tb/books/${book.id}`)}>
							<BookOpen class="size-3.5" />
							Open
						</Button>
						<Button size="sm" variant="outline" onclick={() => goto(`/tb/books/${book.id}/chapter-splitter`)}>
							<LayoutList class="size-3.5" />
							Chapters
						</Button>
						<Button size="sm" variant="outline" onclick={() => goto(`/tb/books/${book.id}/pdf-cutter`)}>
							<Scissors class="size-3.5" />
							PDF Cutter
						</Button>
						<Button size="sm" variant="outline" onclick={() => goto(`/tb/books/${book.id}/auto-cutter`)}>
							<Zap class="size-3.5" />
							Auto-Cutter
						</Button>
						<Button size="sm" variant="outline" onclick={() => goto(`/tb/books/${book.id}/anki-builder`)}>
							<Layers class="size-3.5" />
							Export
						</Button>
						<div class="flex-1"></div>
						<Button variant="ghost" size="icon" class="size-8" title="Rename" onclick={() => { editingBook = book.id; editBookTitle = book.title; }}>
							<Pencil class="size-3.5" />
						</Button>
						<Button variant="ghost" size="icon" class="size-8 text-destructive hover:text-destructive" title="Delete" onclick={() => (deleteBookId = book.id)}>
							<Trash2 class="size-3.5" />
						</Button>
					</Card.Footer>
				</Card.Root>
			{/each}
		</div>

		<!-- Empty state is shown only when the topic has zero books -->
		{#if (topic.books ?? []).length === 0}
			<Empty class="py-16">
				<EmptyHeader>
					<EmptyTitle>No books yet</EmptyTitle>
					<EmptyDescription>Upload PDF books above to start building your library.</EmptyDescription>
				</EmptyHeader>
			</Empty>
		{/if}
	</div>
{/if}

<!-- Topic deletion confirmation -->
<AlertDialog.Root open={deleteTopicOpen} onOpenChange={(o) => (deleteTopicOpen = o)}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete topic?</AlertDialog.Title>
			<AlertDialog.Description>Books will become unassigned. This action cannot be undone.</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action class="bg-destructive text-destructive-foreground hover:bg-destructive/90" onclick={confirmDeleteTopic}>
				Delete
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>

<!-- Book deletion confirmation -->
<AlertDialog.Root open={deleteBookId !== null} onOpenChange={(o) => !o && (deleteBookId = null)}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete book?</AlertDialog.Title>
			<AlertDialog.Description>This will permanently delete the book. This action cannot be undone.</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel onclick={() => (deleteBookId = null)}>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action class="bg-destructive text-destructive-foreground hover:bg-destructive/90" onclick={confirmDeleteBook}>
				Delete
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
