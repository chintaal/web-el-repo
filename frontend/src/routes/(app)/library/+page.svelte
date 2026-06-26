<script lang="ts">
	import { goto, invalidateAll } from '$app/navigation';
	import { apiClient } from '$lib/api/client';
	import type { Area } from '$lib/api/client';
	import {
		areas,
		sidebarExpandedAreas,
		currentAreaId,
		currentTopicId
	} from '$lib/stores/library';
	import { toast } from '$lib/stores/toast';
	import UploadZone from '$lib/tb/components/UploadZone.svelte';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import { cn, formatFileSize } from '$lib/utils.js';
	import Search from '@lucide/svelte/icons/search';
	import Plus from '@lucide/svelte/icons/plus';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import FileText from '@lucide/svelte/icons/file-text';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import GripVertical from '@lucide/svelte/icons/grip-vertical';
	import Upload from '@lucide/svelte/icons/upload';
	import Layers from '@lucide/svelte/icons/layers';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	let showNewArea = $state(false);
	let newAreaName = $state('');
	let newAreaIcon = $state('📁');
	let newAreaColor = $state('#6366f1');
	let searchQuery = $state('');
	let creating = $state(false);
	let dragOverAreaId = $state<number | null>(null);

	const COLORS = [
		{ value: '#6366f1', label: 'Indigo' },
		{ value: '#3b82f6', label: 'Blue' },
		{ value: '#10b981', label: 'Emerald' },
		{ value: '#f59e0b', label: 'Amber' },
		{ value: '#ef4444', label: 'Red' },
		{ value: '#8b5cf6', label: 'Violet' },
		{ value: '#ec4899', label: 'Pink' },
		{ value: '#14b8a6', label: 'Teal' },
		{ value: '#f97316', label: 'Orange' },
		{ value: '#64748b', label: 'Slate' },
	];

	$effect(() => {
		currentAreaId.set(null);
		currentTopicId.set(null);
	});

	$effect(() => {
		data.library.then(({ areas: loadedAreas }) => {
			areas.set(loadedAreas);
		});
	});

	function filterAreas(list: Area[]) {
		if (!searchQuery.trim()) return list;
		const q = searchQuery.toLowerCase();
		return list.filter(
			(a) =>
				a.name.toLowerCase().includes(q) ||
				(a.topics ?? []).some((t) => t.name.toLowerCase().includes(q))
		);
	}

	function countTopics(list: Area[]) {
		return list.reduce((acc, a) => acc + (a.topics?.length ?? 0), 0);
	}

	function countBooks(list: Area[]) {
		return list.reduce(
			(acc, a) => acc + (a.topics ?? []).reduce((s, t) => s + t.book_count, 0),
			0
		);
	}

	async function refreshLibrary() {
		await invalidateAll();
	}

	async function createArea() {
		const name = newAreaName.trim();
		if (!name || creating) return;
		creating = true;
		try {
			await apiClient.createArea({ name, icon: newAreaIcon, color: newAreaColor });
			newAreaName = '';
			newAreaIcon = '📁';
			newAreaColor = '#6366f1';
			showNewArea = false;
			await refreshLibrary();
			toast.success(`"${name}" created`);
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to create area');
		} finally {
			creating = false;
		}
	}

	function openArea(id: number) {
		sidebarExpandedAreas.update((s) => { s.add(id); return new Set(s); });
		goto(`/library/area/${id}`);
	}

	function areaBookCount(area: Area): number {
		return (area.topics ?? []).reduce((sum, t) => sum + t.book_count, 0);
	}

	function onDragOverArea(e: DragEvent, id: number) {
		e.preventDefault();
		dragOverAreaId = id;
	}
	function onDragLeaveArea() { dragOverAreaId = null; }

	async function onDropArea(e: DragEvent, id: number) {
		e.preventDefault();
		dragOverAreaId = null;
		const payload = e.dataTransfer?.getData('text/plain');
		if (!payload?.startsWith('book:')) return;
		const bookId = parseInt(payload.split(':')[1], 10);
		const area = $areas.find((a) => a.id === id);
		if (area?.topics?.length) {
			try {
				await apiClient.moveBookToTopic(bookId, area.topics[0].id);
				await refreshLibrary();
				toast.success('Book moved');
			} catch (e: unknown) {
				toast.error(e instanceof Error ? e.message : 'Failed to move');
			}
		} else {
			toast.warning('Create a topic in this area first');
		}
	}

	function onBookDragStart(e: DragEvent, bookId: number) {
		if (e.dataTransfer) {
			e.dataTransfer.effectAllowed = 'move';
			e.dataTransfer.setData('text/plain', `book:${bookId}`);
		}
	}
</script>

<!-- ── Create area dialog ──────────────────────────────────────── -->
<Dialog.Root bind:open={showNewArea}>
	<Dialog.Content class="sm:max-w-sm">
		<Dialog.Header>
			<Dialog.Title class="font-display text-lg font-semibold">New Area</Dialog.Title>
			<Dialog.Description class="text-sm text-muted-foreground">Areas group related topics and books together.</Dialog.Description>
		</Dialog.Header>
		<div class="space-y-4 py-1">
			<div class="space-y-1.5">
				<Label for="area-name" class="text-sm font-medium">Name</Label>
				<Input
					id="area-name"
					placeholder="e.g. Computer Science, Literature…"
					bind:value={newAreaName}
					class="h-9"
					onkeydown={(e) => {
						if (e.key === 'Enter') createArea();
						if (e.key === 'Escape') showNewArea = false;
					}}
				/>
			</div>
			<div class="flex gap-4">
				<div class="shrink-0 space-y-1.5">
					<Label for="area-icon" class="text-sm font-medium">Icon</Label>
					<Input
						id="area-icon"
						bind:value={newAreaIcon}
						class="h-9 w-14 text-center text-lg"
						maxlength={4}
					/>
				</div>
				<div class="flex-1 space-y-1.5">
					<Label class="text-sm font-medium">Color</Label>
					<div class="flex flex-wrap gap-1.5 pt-0.5">
						{#each COLORS as c (c.value)}
							<button
								type="button"
								class={cn(
									'h-6 w-6 rounded-full border-2 transition-all hover:scale-110',
									newAreaColor === c.value
										? 'border-foreground/50 scale-110'
										: 'border-transparent hover:border-foreground/20'
								)}
								style="background: {c.value}"
								onclick={() => (newAreaColor = c.value)}
								title={c.label}
							></button>
						{/each}
					</div>
				</div>
			</div>
			{#if newAreaName.trim()}
				<div class="flex items-center gap-2.5 rounded-lg border border-border/60 bg-muted/30 px-3 py-2.5">
					<span class="h-2 w-2 shrink-0 rounded-full" style="background: {newAreaColor}"></span>
					<span class="text-base leading-none">{newAreaIcon}</span>
					<span class="truncate text-sm font-semibold text-foreground">{newAreaName}</span>
				</div>
			{/if}
		</div>
		<Dialog.Footer class="gap-2">
			<Button variant="ghost" size="sm" onclick={() => (showNewArea = false)}>Cancel</Button>
			<Button size="sm" onclick={createArea} disabled={!newAreaName.trim() || creating}>
				{#if creating}
					<Spinner class="h-3.5 w-3.5" />
					Creating…
				{:else}
					Create area
				{/if}
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>

{#await data.library}
	<div
		class="mx-auto max-w-5xl px-6 py-10 pb-20"
		aria-busy="true"
		aria-label="Loading library"
	>
		<header class="mb-10">
			<div class="flex items-start justify-between gap-4">
				<div class="flex-1 space-y-2">
					<Skeleton class="h-8 w-28" />
					<Skeleton class="h-4 w-full max-w-md" />
				</div>
				<Skeleton class="h-9 w-28 shrink-0 rounded-md" />
			</div>
			<Skeleton class="mt-5 h-4 w-52" />
		</header>

		<div class="mb-12 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
			{#each [1, 2, 3, 4, 5, 6] as i (i)}
				<Skeleton class="h-36 w-full rounded-xl" />
			{/each}
		</div>

		<div class="mb-12 space-y-3">
			<Skeleton class="h-5 w-24" />
			<Skeleton class="h-4 w-72 max-w-full" />
			<Skeleton class="h-28 w-full rounded-xl" />
		</div>

		<div class="space-y-4">
			<Skeleton class="h-5 w-32" />
			<Skeleton class="h-4 w-40" />
			<Skeleton class="h-40 w-full rounded-xl" />
		</div>
	</div>
{:then { areas: loadedAreas, unassignedBooks }}

	<div class="mx-auto max-w-5xl px-6 py-10 pb-20 animate-in">

		<!-- ── Page header ─────────────────────────────────────────────── -->
		<header class="mb-10">
			<div class="flex items-start justify-between gap-4">
				<div>
					<h1 class="font-display text-[1.875rem] font-bold leading-tight tracking-tight text-foreground">
						Library
					</h1>
					<p class="mt-1 text-sm text-muted-foreground">
						Organize books by area and topic, then run the guided pipeline: Structure → Cut → Ankify
					</p>
				</div>
				<Button
					onclick={() => (showNewArea = true)}
					class="mt-1 h-9 gap-2 px-4 text-sm font-medium shrink-0"
				>
					<Plus class="h-4 w-4" />
					New Area
				</Button>
			</div>

			{#if loadedAreas.length > 0}
				<div class="mt-5 flex items-center gap-4">
					<div class="flex items-center gap-1.5 text-xs text-muted-foreground">
						<Layers class="h-3.5 w-3.5" />
						<span class="tabular-nums font-medium text-foreground">{loadedAreas.length}</span>
						<span>{loadedAreas.length === 1 ? 'area' : 'areas'}</span>
					</div>
					<div class="h-3.5 w-px bg-border"></div>
					<div class="flex items-center gap-1.5 text-xs text-muted-foreground">
						<span class="tabular-nums font-medium text-foreground">{countTopics(loadedAreas)}</span>
						<span>{countTopics(loadedAreas) === 1 ? 'topic' : 'topics'}</span>
					</div>
					<div class="h-3.5 w-px bg-border"></div>
					<div class="flex items-center gap-1.5 text-xs text-muted-foreground">
						<span class="tabular-nums font-medium text-foreground">{countBooks(loadedAreas)}</span>
						<span>{countBooks(loadedAreas) === 1 ? 'book' : 'books'}</span>
					</div>
				</div>
			{/if}
		</header>

		<!-- ── Toolbar ─────────────────────────────────────────────────── -->
		{#if loadedAreas.length > 0}
			<div class="mb-6">
				<div class="relative w-full max-w-xs">
					<Search class="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground/50" />
					<Input
						type="text"
						placeholder="Search areas and topics…"
						bind:value={searchQuery}
						class="h-9 border-border/70 bg-muted/30 pl-9 text-sm placeholder:text-muted-foreground/50 focus-visible:bg-background"
					/>
				</div>
			</div>
		{/if}

		<!-- ── Areas grid ─────────────────────────────────────────────── -->
		{#if filterAreas(loadedAreas).length > 0}
			<section class="mb-12 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-label="Areas">
				{#each filterAreas(loadedAreas) as area (area.id)}
					{@const bookCount = areaBookCount(area)}
					{@const topicCount = (area.topics ?? []).length}
					<button
						type="button"
						onclick={() => openArea(area.id)}
						ondragover={(e) => onDragOverArea(e, area.id)}
						ondragleave={onDragLeaveArea}
						ondrop={(e) => onDropArea(e, area.id)}
						class={cn(
							'group relative w-full cursor-pointer overflow-hidden rounded-xl border bg-card text-left',
							'shadow-[var(--shadow-xs)] transition-all duration-200',
							'hover:shadow-[var(--shadow-md)] hover:-translate-y-px',
							'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-offset-2',
							dragOverAreaId === area.id
								? 'border-primary/40 bg-primary/3 ring-1 ring-primary/30'
								: 'border-border hover:border-border/80'
						)}
					>
						<div
							class="absolute inset-x-0 top-0 h-0.5 opacity-80"
							style="background: {area.color || '#6366f1'}"
						></div>

						<div class="px-4 pb-4 pt-5">
							<div class="flex items-start justify-between gap-2">
								<div class="flex items-center gap-2.5">
									<span class="text-xl leading-none">{area.icon || '📁'}</span>
									<span class="text-sm font-semibold text-foreground leading-tight truncate">
										{area.name}
									</span>
								</div>
								<ChevronRight
									class="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground/30 transition-all duration-200 group-hover:text-muted-foreground/60 group-hover:translate-x-0.5"
								/>
							</div>

							<div class="mt-2.5 flex items-center gap-3 text-[11px] tabular-nums text-muted-foreground/60">
								<span>{topicCount} {topicCount === 1 ? 'topic' : 'topics'}</span>
								{#if bookCount > 0}
									<span class="h-0.5 w-0.5 rounded-full bg-muted-foreground/40"></span>
									<span>{bookCount} {bookCount === 1 ? 'book' : 'books'}</span>
								{/if}
							</div>

							{#if topicCount > 0}
								<div class="mt-3 flex flex-wrap gap-1.5">
									{#each (area.topics ?? []).slice(0, 3) as topic (topic.id)}
										<span
											class="inline-flex items-center gap-1 rounded-md border border-border/50 bg-muted/60 px-1.5 py-0.5 text-[11px] font-medium leading-tight text-muted-foreground/80"
										>
											<span class="text-[10px] leading-none">{topic.icon || '📄'}</span>
											{topic.name}
										</span>
									{/each}
									{#if topicCount > 3}
										<span
											class="inline-flex items-center rounded-md border border-border/40 bg-muted/40 px-1.5 py-0.5 text-[11px] leading-tight text-muted-foreground/50"
										>
											+{topicCount - 3} more
										</span>
									{/if}
								</div>
							{:else}
								<p class="mt-3 text-[11px] italic text-muted-foreground/40">No topics yet</p>
							{/if}
						</div>
					</button>
				{/each}
			</section>

		{:else if loadedAreas.length === 0}
			<div class="mb-12 flex flex-col items-center py-20 text-center">
				<div class="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl border border-border/60 bg-gradient-to-b from-muted/60 to-muted">
					<BookOpen class="h-7 w-7 text-muted-foreground/50" />
				</div>
				<h3 class="font-display text-base font-semibold text-foreground">Your library is empty</h3>
				<p class="mt-1.5 max-w-[240px] text-sm text-muted-foreground leading-relaxed">
					Create your first area to start organizing books by subject.
				</p>
				<Button
					onclick={() => (showNewArea = true)}
					class="mt-6 h-9 gap-2 px-5 text-sm"
				>
					<Plus class="h-4 w-4" />
					Create first area
				</Button>
			</div>

		{:else}
			<div class="mb-12 flex flex-col items-center py-16 text-center">
				<div class="mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-border/60 bg-muted/50">
					<Search class="h-5 w-5 text-muted-foreground/50" />
				</div>
				<h3 class="text-sm font-semibold text-foreground">No matching areas</h3>
				<p class="mt-1 text-sm text-muted-foreground">Try a different search term.</p>
				<button
					class="mt-3 text-sm text-primary hover:underline"
					onclick={() => (searchQuery = '')}
				>
					Clear search
				</button>
			</div>
		{/if}

		<!-- ── Unassigned books ────────────────────────────────────────── -->
		{#if unassignedBooks.length > 0}
			<section class="mb-12">
				<div class="mb-4 flex items-center justify-between">
					<div>
						<h2 class="font-display text-sm font-semibold text-foreground">Unassigned</h2>
						<p class="mt-0.5 text-xs text-muted-foreground">
							{unassignedBooks.length} {unassignedBooks.length === 1 ? 'book' : 'books'} not yet filed — drag onto an area to organize
						</p>
					</div>
				</div>
				<div class="overflow-hidden rounded-xl border border-border bg-card shadow-[var(--shadow-xs)]">
					{#each unassignedBooks as book, i (book.id)}
						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div
							class={cn(
								'group flex cursor-grab items-center gap-3 px-4 py-3 transition-colors duration-150 active:cursor-grabbing hover:bg-muted/40',
								i > 0 && 'border-t border-border/60'
							)}
							draggable="true"
							ondragstart={(e) => onBookDragStart(e, book.id)}
						>
							<GripVertical
								class="h-3.5 w-3.5 shrink-0 text-muted-foreground/20 transition-colors group-hover:text-muted-foreground/50"
							/>
							<div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted/60 text-muted-foreground">
								<FileText class="h-4 w-4" />
							</div>
							<div class="min-w-0 flex-1">
								<p class="truncate text-sm font-medium text-foreground">{book.title}</p>
								<p class="text-[11px] text-muted-foreground/60 tabular-nums">
									{book.total_pages}p · {formatFileSize(book.file_size)}
								</p>
							</div>
							<Button
								variant="ghost"
								size="sm"
								class="h-7 shrink-0 px-2.5 text-xs text-muted-foreground opacity-0 transition-all group-hover:opacity-100 hover:text-foreground"
								onclick={() => goto(`/tb/books/${book.id}`)}
							>
								Open →
							</Button>
						</div>
					{/each}
				</div>
			</section>
		{/if}

		<!-- ── Upload ──────────────────────────────────────────────────── -->
		<section>
			<div class="mb-4 flex items-center gap-2.5">
				<div class="flex h-7 w-7 items-center justify-center rounded-lg bg-muted/70">
					<Upload class="h-3.5 w-3.5 text-muted-foreground" />
				</div>
				<div>
					<h2 class="font-display text-sm font-semibold text-foreground">Upload a book</h2>
					<p class="text-xs text-muted-foreground">Add a PDF to your library</p>
				</div>
			</div>
			<UploadZone />
		</section>

	</div>
{/await}
