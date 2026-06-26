<script lang="ts">
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { apiClient } from '$lib/api/client';
	import type { Area, Topic } from '$lib/api/client';
	import {
		areas,
		currentAreaId,
		currentTopicId,
		sidebarExpandedAreas,
		loadAreas
	} from '$lib/stores/library';
	import { toast } from '$lib/stores/toast';
	import * as Breadcrumb from '$lib/components/ui/breadcrumb/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import * as AlertDialog from '$lib/components/ui/alert-dialog/index.js';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import { cn, formatFileSize } from '$lib/utils.js';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Plus from '@lucide/svelte/icons/plus';
	import FileText from '@lucide/svelte/icons/file-text';
	import GripVertical from '@lucide/svelte/icons/grip-vertical';
	import FolderOpen from '@lucide/svelte/icons/folder-open';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let areaId = $derived(Number($page.params.id));
	let area = $state<Area | null>(null);
	let topics = $state<Topic[]>([]);
	let loading = $state(true);

	let showNewTopic = $state(false);
	let newTopicName = $state('');
	let newTopicIcon = $state('📄');
	let editingAreaName = $state(false);
	let editName = $state('');
	let editingTopic = $state<number | null>(null);
	let editTopicName = $state('');
	let deleteAreaOpen = $state(false);
	let deleteTopicId = $state<number | null>(null);

	$effect(() => {
		if (areaId) {
			currentAreaId.set(areaId);
			currentTopicId.set(null);
			sidebarExpandedAreas.update((s) => { s.add(areaId); return new Set(s); });
			load();
		}
	});

	async function load() {
		loading = true;
		try {
			area = await apiClient.getArea(areaId);
			editName = area.name;
			const topicList = await apiClient.listTopics(areaId);
			topics = await Promise.all(topicList.map((t) => apiClient.getTopic(t.id)));
		} catch (e) {
			console.error(e);
		} finally {
			loading = false;
		}
	}

	async function createTopic() {
		const name = newTopicName.trim();
		if (!name) return;
		try {
			await apiClient.createTopic({ area_id: areaId, name, icon: newTopicIcon });
			newTopicName = '';
			showNewTopic = false;
			await load();
			await loadAreas({ force: true });
			toast.success(`Topic "${name}" created`);
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to create topic');
		}
	}

	async function renameArea() {
		const name = editName.trim();
		if (!name || !area) return;
		try {
			await apiClient.updateArea(areaId, { name });
			editingAreaName = false;
			await load();
			await loadAreas({ force: true });
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to rename');
		}
	}

	async function confirmDeleteArea() {
		try {
			await apiClient.deleteArea(areaId);
			await loadAreas({ force: true });
			goto('/library');
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to delete');
		} finally {
			deleteAreaOpen = false;
		}
	}

	async function renameTopic(topicId: number) {
		const name = editTopicName.trim();
		if (!name) return;
		try {
			await apiClient.updateTopic(topicId, { name });
			editingTopic = null;
			await load();
			await loadAreas({ force: true });
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to rename');
		}
	}

	async function confirmDeleteTopic() {
		if (deleteTopicId === null) return;
		const id = deleteTopicId;
		deleteTopicId = null;
		try {
			await apiClient.deleteTopic(id);
			await load();
			await loadAreas({ force: true });
			toast.success('Topic deleted');
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to delete');
		}
	}

	let dragOverTopicId = $state<number | null>(null);
	let dragTopicId = $state<number | null>(null);
	let dragOverTarget = $state<number | null>(null);
	let dragBookId = $state<number | null>(null);

	function onBookDragStart(e: DragEvent, bookId: number) {
		dragBookId = bookId;
		if (e.dataTransfer) {
			e.dataTransfer.effectAllowed = 'move';
			e.dataTransfer.setData('text/plain', `book:${bookId}`);
			e.dataTransfer.setData('application/x-book-id', String(bookId));
		}
	}

	function onBookDragEnd() { dragBookId = null; }

	function onTopicDragOver(e: DragEvent, topicId: number) {
		e.preventDefault();
		e.stopPropagation();
		if (e.dataTransfer?.types.includes('application/x-book-id')) {
			dragOverTopicId = topicId;
			dragOverTarget = null;
		} else if (e.dataTransfer?.types.includes('application/x-topic-reorder')) {
			dragOverTarget = topicId;
			dragOverTopicId = null;
		}
	}

	function onTopicDragLeave(e: DragEvent) {
		const related = e.relatedTarget as Node | null;
		const current = e.currentTarget as HTMLElement;
		if (!current.contains(related)) {
			dragOverTopicId = null;
			dragOverTarget = null;
		}
	}

	async function onTopicDrop(e: DragEvent, topicId: number) {
		e.preventDefault();
		e.stopPropagation();
		dragOverTopicId = null;
		dragOverTarget = null;
		dragBookId = null;
		const data = e.dataTransfer?.getData('text/plain');
		if (data?.startsWith('book:')) {
			const bookId = parseInt(data.split(':')[1], 10);
			if (!Number.isNaN(bookId)) {
				try {
					await apiClient.moveBookToTopic(bookId, topicId);
					await load();
					await loadAreas({ force: true });
					toast.success('Book moved');
				} catch (err: unknown) {
					toast.error(err instanceof Error ? err.message : 'Failed to move');
				}
			}
		}
	}

	function onTopicDragStart(e: DragEvent, topicId: number) {
		e.stopPropagation();
		dragTopicId = topicId;
		if (e.dataTransfer) {
			e.dataTransfer.effectAllowed = 'move';
			e.dataTransfer.setData('text/plain', `topic:${topicId}`);
			e.dataTransfer.setData('application/x-topic-reorder', String(topicId));
		}
	}

	function onTopicReorderOver(e: DragEvent, topicId: number) {
		e.preventDefault();
		if (e.dataTransfer?.types.includes('application/x-topic-reorder')) {
			dragOverTarget = topicId;
		}
	}

	async function onTopicReorderDrop(e: DragEvent, targetTopicId: number) {
		e.preventDefault();
		e.stopPropagation();
		dragOverTarget = null;
		const data = e.dataTransfer?.getData('text/plain');
		if (data?.startsWith('topic:') && dragTopicId !== null && dragTopicId !== targetTopicId) {
			const ids = topics.map((t) => t.id);
			const fromIdx = ids.indexOf(dragTopicId);
			const toIdx = ids.indexOf(targetTopicId);
			if (fromIdx !== -1 && toIdx !== -1) {
				ids.splice(fromIdx, 1);
				ids.splice(toIdx, 0, dragTopicId);
				try {
					await apiClient.reorderTopics(areaId, ids);
					await load();
					await loadAreas({ force: true });
					toast.success('Topics reordered');
				} catch (err: unknown) {
					toast.error(err instanceof Error ? err.message : 'Failed to reorder');
				}
			}
		}
		dragTopicId = null;
	}
</script>

{#if loading}
	<div class="mx-auto max-w-3xl px-6 py-10">
		<Skeleton class="mb-1.5 h-4 w-32" />
		<Skeleton class="mb-8 h-24 w-full rounded-xl" />
		<div class="space-y-3">
			{#each [1, 2, 3] as _, i (i)}
				<Skeleton class="h-28 w-full rounded-xl" />
			{/each}
		</div>
	</div>

{:else if area}
	<div class="mx-auto max-w-3xl px-6 py-8 pb-20 animate-in">

		<!-- Breadcrumb -->
		<Breadcrumb.Root class="mb-6">
			<Breadcrumb.List class="text-xs">
				<Breadcrumb.Item>
					<Breadcrumb.Link href="/library" class="text-muted-foreground/70 hover:text-foreground transition-colors">Library</Breadcrumb.Link>
				</Breadcrumb.Item>
				<Breadcrumb.Separator>
					<ChevronRight class="h-3.5 w-3.5 text-muted-foreground/40" />
				</Breadcrumb.Separator>
				<Breadcrumb.Page class="font-medium">{area.name}</Breadcrumb.Page>
			</Breadcrumb.List>
		</Breadcrumb.Root>

		<!-- Area header card -->
		<div
			class="mb-8 overflow-hidden rounded-xl border border-border bg-card shadow-[var(--shadow-xs)]"
			style="border-top: 3px solid {area.color || 'var(--primary)'}"
		>
			<div class="flex items-start justify-between gap-4 px-5 py-4">
				<div class="flex items-center gap-3.5">
					<div
						class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-border/60 text-2xl"
						style="background: {area.color || 'var(--primary)'}18"
					>
						{area.icon || '📁'}
					</div>
					<div>
						{#if editingAreaName}
							<Input
								class="h-8 w-64 text-base font-bold"
								bind:value={editName}
								onkeydown={(e) => {
									if (e.key === 'Enter') renameArea();
									if (e.key === 'Escape') editingAreaName = false;
								}}
								onblur={renameArea}
							/>
						{:else}
							<h1
								class="cursor-default text-xl font-bold tracking-tight text-foreground"
								style="font-family: var(--font-display)"
								ondblclick={() => (editingAreaName = true)}
							>
								{area.name}
							</h1>
						{/if}
						<div class="mt-0.5 flex items-center gap-2.5 text-xs text-muted-foreground/70 tabular-nums">
							<span>{topics.length} {topics.length === 1 ? 'topic' : 'topics'}</span>
							<span class="h-1 w-1 rounded-full bg-muted-foreground/30"></span>
							<span>{topics.reduce((s, t) => s + (t.books?.length ?? 0), 0)} books</span>
						</div>
					</div>
				</div>
				<div class="flex shrink-0 items-center gap-1">
					<Button
						variant="ghost"
						size="icon"
						class="h-8 w-8 text-muted-foreground hover:text-foreground"
						title="Rename area"
						onclick={() => (editingAreaName = true)}
					>
						<Pencil class="h-4 w-4" />
					</Button>
					<Button
						variant="ghost"
						size="icon"
						class="h-8 w-8 text-muted-foreground hover:text-destructive hover:bg-destructive/8"
						title="Delete area"
						onclick={() => (deleteAreaOpen = true)}
					>
						<Trash2 class="h-4 w-4" />
					</Button>
				</div>
			</div>
		</div>

		<!-- Topics header -->
		<div class="mb-4 flex items-center justify-between">
			<h2 class="text-base font-semibold tracking-tight text-foreground" style="font-family: var(--font-display)">
				Topics
			</h2>
			<Button size="sm" onclick={() => { showNewTopic = true; newTopicName = ''; }} class="h-8 gap-1.5 px-3 text-xs">
				<Plus class="h-3.5 w-3.5" />
				Add topic
			</Button>
		</div>

		<!-- New topic form -->
		{#if showNewTopic}
			<div class="mb-4 flex items-center gap-2 rounded-xl border border-border bg-card px-4 py-3 shadow-[var(--shadow-xs)]">
				<Input
					class="flex-1 h-8 text-sm"
					placeholder="Topic name…"
					bind:value={newTopicName}
					onkeydown={(e) => {
						if (e.key === 'Enter') createTopic();
						if (e.key === 'Escape') showNewTopic = false;
					}}
				/>
				<Input class="h-8 w-12 text-center text-base" bind:value={newTopicIcon} maxlength={4} />
				<Button size="sm" onclick={createTopic} class="h-8 px-3 text-xs">Create</Button>
				<Button variant="ghost" size="sm" onclick={() => (showNewTopic = false)} class="h-8 px-3 text-xs">Cancel</Button>
			</div>
		{/if}

		<!-- Topic cards -->
		<div class="space-y-2.5">
			{#each topics as topic (topic.id)}
				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<div
					class={cn(
						'rounded-xl border bg-card shadow-[var(--shadow-xs)] transition-all duration-200',
						dragOverTopicId === topic.id
							? 'border-primary/40 ring-1 ring-primary/25 shadow-[var(--shadow-sm)]'
							: 'border-border hover:border-border/80 hover:shadow-[var(--shadow-sm)]',
						dragOverTarget === topic.id && dragTopicId !== null && 'border-dashed border-muted-foreground/30'
					)}
					ondragover={(e) => { onTopicDragOver(e, topic.id); onTopicReorderOver(e, topic.id); }}
					ondragleave={onTopicDragLeave}
					ondrop={(e) => { onTopicDrop(e, topic.id); onTopicReorderDrop(e, topic.id); }}
				>
					<!-- Topic header -->
					<div class="flex items-center gap-2 px-4 py-3">
						<!-- Grip handle -->
						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div
							draggable="true"
							class="flex cursor-grab items-center rounded-md p-1 text-muted-foreground/25 hover:text-muted-foreground/60 hover:bg-muted/60 active:cursor-grabbing transition-all duration-150"
							ondragstart={(e) => onTopicDragStart(e, topic.id)}
							aria-label="Drag to reorder"
							role="button"
							tabindex="-1"
						>
							<GripVertical class="h-4 w-4" />
						</div>

						<span class="text-lg leading-none" style="color: {topic.color || area.color || 'var(--primary)'}">
							{topic.icon || '📄'}
						</span>

						{#if editingTopic === topic.id}
							<Input
								class="h-8 flex-1 text-sm font-semibold"
								bind:value={editTopicName}
								onkeydown={(e) => {
									if (e.key === 'Enter') renameTopic(topic.id);
									if (e.key === 'Escape') editingTopic = null;
								}}
								onblur={() => renameTopic(topic.id)}
							/>
						{:else}
							<button
								class="flex-1 truncate text-left text-sm font-semibold text-foreground hover:text-primary transition-colors"
								onclick={() => goto(`/library/topic/${topic.id}`)}
								ondblclick={(e) => {
									e.stopPropagation();
									editingTopic = topic.id;
									editTopicName = topic.name;
								}}
							>
								{topic.name}
							</button>
						{/if}

						<Badge
							variant="secondary"
							class="shrink-0 text-[11px] tabular-nums h-5 px-2"
						>
							{(topic.books ?? []).length}
						</Badge>
						<div class="flex shrink-0 gap-0.5">
							<Button
								variant="ghost"
								size="icon"
								class="h-7 w-7 text-muted-foreground/50 hover:text-foreground"
								title="Rename"
								onclick={() => { editingTopic = topic.id; editTopicName = topic.name; }}
							>
								<Pencil class="h-3.5 w-3.5" />
							</Button>
							<Button
								variant="ghost"
								size="icon"
								class="h-7 w-7 text-muted-foreground/50 hover:text-destructive hover:bg-destructive/8"
								title="Delete"
								onclick={() => (deleteTopicId = topic.id)}
							>
								<Trash2 class="h-3.5 w-3.5" />
							</Button>
						</div>
					</div>

					<!-- Book list -->
					{#if (topic.books ?? []).length > 0}
						<div class="border-t border-border/60">
							{#each (topic.books ?? []) as book (book.id)}
								<div
									draggable="true"
									class={cn(
										'flex cursor-grab items-center gap-3 px-4 py-2.5 transition-colors duration-150 active:cursor-grabbing hover:bg-muted/30',
										dragBookId === book.id && 'opacity-40'
									)}
									style="padding-left: 3.25rem"
									ondragstart={(e) => onBookDragStart(e, book.id)}
									ondragend={onBookDragEnd}
								>
									<FileText class="h-3.5 w-3.5 shrink-0 text-muted-foreground/50" />
									<button
										type="button"
										class="min-w-0 flex-1 truncate text-left text-sm text-foreground/80 hover:text-primary hover:underline underline-offset-2 transition-colors"
										onclick={() => goto(`/tb/books/${book.id}`)}
									>
										{book.title}
									</button>
									<span class="shrink-0 text-[11px] text-muted-foreground/50 tabular-nums">
										{book.total_pages}p · {formatFileSize(book.file_size)}
									</span>
								</div>
							{/each}
						</div>
					{:else}
						<p class="border-t border-border/60 px-14 py-3 text-xs italic text-muted-foreground/40">
							No books yet — open the topic to upload
						</p>
					{/if}
				</div>
			{/each}
		</div>

		{#if topics.length === 0 && !showNewTopic}
			<div class="flex flex-col items-center py-16 text-center">
				<div class="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-border/60 bg-muted/50">
					<FolderOpen class="h-6 w-6 text-muted-foreground/40" />
				</div>
				<h3 class="text-sm font-semibold text-foreground">No topics yet</h3>
				<p class="mt-1 max-w-[220px] text-sm text-muted-foreground">
					Create a topic to start organizing books in this area.
				</p>
				<Button
					onclick={() => { showNewTopic = true; newTopicName = ''; }}
					class="mt-5 h-8 gap-1.5 px-4 text-xs"
				>
					<Plus class="h-3.5 w-3.5" />
					Create topic
				</Button>
			</div>
		{/if}
	</div>
{/if}

<!-- Delete area confirmation -->
<AlertDialog.Root open={deleteAreaOpen} onOpenChange={(o) => (deleteAreaOpen = o)}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete area?</AlertDialog.Title>
			<AlertDialog.Description>
				This will delete this area and all its topics. Books will become unassigned. This cannot be undone.
			</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action
				class="bg-destructive text-destructive-foreground hover:bg-destructive/90"
				onclick={confirmDeleteArea}
			>
				Delete area
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>

<!-- Delete topic confirmation -->
<AlertDialog.Root open={deleteTopicId !== null} onOpenChange={(o) => !o && (deleteTopicId = null)}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete topic?</AlertDialog.Title>
			<AlertDialog.Description>
				Its books will become unassigned. This action cannot be undone.
			</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel onclick={() => (deleteTopicId = null)}>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action
				class="bg-destructive text-destructive-foreground hover:bg-destructive/90"
				onclick={confirmDeleteTopic}
			>
				Delete topic
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
