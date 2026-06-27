<script lang="ts">
	import { goto } from '$app/navigation';
	import {
		workspace,
		chapterList,
		totalCardCount,
		processingUnitList,
		previewHighlightedChapterId
	} from '$lib/tb/stores/bookWorkspace';
	import type { ChapterTreeNode } from '$lib/api/client';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import FolderOpen from '@lucide/svelte/icons/folder-open';
	import File from '@lucide/svelte/icons/file';
	import Scissors from '@lucide/svelte/icons/scissors';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import Settings2 from '@lucide/svelte/icons/settings-2';
	import Plus from '@lucide/svelte/icons/plus';
	import X from '@lucide/svelte/icons/x';

	interface Props {
		open?: boolean;
		onOpenChange?: (open: boolean) => void;
		onOpenManager?: () => void;
	}
	let { open = false, onOpenChange, onOpenManager }: Props = $props();

	function closeMobile() {
		onOpenChange?.(false);
	}

	let collapsed = $state<Set<number>>(new Set());
	let checked = $state<Set<number>>(new Set());
	let busy = $state(false);
	let excludedGroupCollapsed = $state(false);

	let flatChapters = $derived($chapterList);
	let processingUnits = $derived($processingUnitList);
	let highlightedChapterId = $derived($previewHighlightedChapterId);
	let includedChapters = $derived(flatChapters.filter((node) => !node.excluded));
	let excludedChapters = $derived(flatChapters.filter((node) => node.excluded));
	let splitCount = $derived(processingUnits.filter((unit) => unit.root.status === 'split').length);
	let includedCount = $derived(includedChapters.length);
	let excludedCount = $derived(excludedChapters.length);
	let cardCount = $derived($totalCardCount);
	let presentLevels = $derived(
		[...new Set(includedChapters.map((node) => node.level))].sort((a, b) => a - b)
	);
	let includedTree = $derived(filterTreeByExcludedState($workspace.tree, false));
	let excludedTree = $derived(filterTreeByExcludedState($workspace.tree, true));

	const LEVEL_ICON_COLOR: Record<number, string> = {
		0: 'text-primary',
		1: 'text-info',
		2: 'text-info/70',
		3: 'text-muted-foreground'
	};

	const LEVEL_LABELS: Record<number, string> = {
		0: 'Chapters',
		1: 'Sections',
		2: 'Subsections',
		3: 'Topics'
	};

	function filterTreeByExcludedState(nodes: ChapterTreeNode[], excluded: boolean): ChapterTreeNode[] {
		const result: ChapterTreeNode[] = [];
		for (const node of nodes) {
			const children = filterTreeByExcludedState(node.children ?? [], excluded);
			if (node.excluded === excluded) {
				result.push({ ...node, children });
			} else {
				result.push(...children);
			}
		}
		return result;
	}

	function sameSet(a: Set<number>, b: Set<number>) {
		if (a.size !== b.size) return false;
		for (const value of a) {
			if (!b.has(value)) return false;
		}
		return true;
	}

	$effect(() => {
		const includedIds = new Set(includedChapters.map((node) => node.id));
		const next = new Set([...checked].filter((id) => includedIds.has(id)));
		if (!sameSet(next, checked)) {
			checked = next;
		}
	});

	function quantify(count: number, singular: string, plural = `${singular}s`) {
		return `${count} ${count === 1 ? singular : plural}`;
	}

	function quickActionClass(active: boolean) {
		return active
			? 'rounded-full bg-primary/10 px-2.5 py-1 font-medium text-primary'
			: 'rounded-full px-2.5 py-1 text-muted-foreground transition-colors duration-150 hover:bg-sidebar-accent hover:text-sidebar-foreground';
	}

	let quickCheckState = $derived.by(() => {
		if (checked.size === 0) return 'none';
		if (includedCount > 0 && checked.size === includedCount) return 'all';

		for (const level of presentLevels) {
			const levelIds = includedChapters
				.filter((node) => node.level === level)
				.map((node) => node.id);
			if (
				levelIds.length > 0 &&
				levelIds.length === checked.size &&
				levelIds.every((id) => checked.has(id))
			) {
				return String(level);
			}
		}

		return 'custom';
	});

	let checkedDescription = $derived.by(() => {
		if (includedCount === 0) return 'Everything is excluded';
		if (quickCheckState === 'none') return 'Nothing checked';
		if (quickCheckState === 'custom') return `${quantify(checked.size, 'item')} checked`;
		if (quickCheckState === 'all') return 'All included items checked';

		const label = LEVEL_LABELS[Number(quickCheckState)]?.toLowerCase() ?? 'items';
		return `All ${label} checked`;
	});

	function toggleCollapse(id: number) {
		const next = new Set(collapsed);
		if (next.has(id)) next.delete(id);
		else next.add(id);
		collapsed = next;
	}

	function toggleChecked(id: number) {
		const next = new Set(checked);
		if (next.has(id)) next.delete(id);
		else next.add(id);
		checked = next;
	}

	function checkAllIncluded() {
		checked = new Set(includedChapters.map((node) => node.id));
	}

	function clearChecked() {
		checked = new Set();
	}

	function checkByLevel(level: number) {
		checked = new Set(
			includedChapters.filter((node) => node.level === level).map((node) => node.id)
		);
	}

	async function includeSelected() {
		if (checked.size === 0 || busy) return;
		busy = true;
		try {
			await workspace.includeOnly([...checked]);
		} finally {
			busy = false;
		}
	}

	async function excludeSelected() {
		if (checked.size === 0 || busy) return;
		busy = true;
		try {
			await workspace.batchExclude([...checked], true, 'manual');
			checked = new Set();
		} finally {
			busy = false;
		}
	}

	async function addBackAll() {
		if (excludedCount === 0 || busy) return;
		busy = true;
		try {
			await workspace.batchExclude(
				excludedChapters.map((node) => node.id),
				false
			);
		} finally {
			busy = false;
		}
	}

	async function addBack(id: number) {
		if (busy) return;
		busy = true;
		try {
			await workspace.batchExclude([id], false);
		} finally {
			busy = false;
		}
	}

	function activateChapter(node: ChapterTreeNode) {
		if (node.excluded) return;
		workspace.setActiveChapter(node.id, 'auto');
	}

	function handleRowKeydown(event: KeyboardEvent, node: ChapterTreeNode) {
		if (event.key !== 'Enter' && event.key !== ' ') return;
		event.preventDefault();
		activateChapter(node);
	}
</script>

{#if open}
	<button
		type="button"
		class="fixed inset-0 z-40 bg-background/60 backdrop-blur-[2px] transition-opacity duration-200 lg:hidden"
		aria-label="Close chapter sidebar"
		onclick={closeMobile}
	></button>
{/if}

<aside
	class="book-chapter-sidebar flex h-svh w-[var(--sidebar-width)] shrink-0 flex-col overflow-hidden border-r bg-sidebar transition-transform duration-200 ease-out fixed inset-y-0 left-0 z-50 lg:static lg:z-auto {open
		? 'translate-x-0'
		: '-translate-x-full'} lg:translate-x-0"
	aria-label="Chapter structure"
>
	<div class="px-4 pb-3 pt-4">
		<div class="mb-1 flex items-center gap-2.5">
			<div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-primary/10">
				<BookOpen class="size-3.5 text-primary" />
			</div>
			<span class="truncate text-sm font-semibold text-sidebar-foreground">
				{$workspace.book?.title ?? '…'}
			</span>
			{#if onOpenManager}
				<button
					type="button"
					title="Manage Chapters"
					class="ml-auto shrink-0 rounded-lg p-1.5 text-muted-foreground transition-colors duration-150 hover:bg-sidebar-accent hover:text-foreground"
					onclick={() => onOpenManager?.()}
				>
					<Settings2 class="size-3.5" />
				</button>
			{/if}
			<button
				type="button"
				class="shrink-0 rounded-lg p-1.5 text-muted-foreground transition-colors duration-150 hover:bg-sidebar-accent hover:text-foreground lg:hidden"
				aria-label="Close chapter sidebar"
				onclick={closeMobile}
			>
				<X class="size-3.5" />
			</button>
		</div>
		<p class="ml-[38px] text-[11px] text-sidebar-foreground/50">
			{quantify($workspace.book?.total_pages ?? 0, 'page')} · {$workspace.stats?.total ?? 0}
			detected · {splitCount} extracted
			{#if excludedCount > 0}
				· <span class="text-muted-foreground/45">{excludedCount} excluded</span>
			{/if}
		</p>
	</div>

	{#if flatChapters.length > 0}
		<div class="space-y-2.5 border-y border-sidebar-border px-4 py-2.5">
			<div class="flex flex-wrap items-center gap-1 text-[11px]">
				<span class="mr-1 font-medium text-muted-foreground/60">Quick check</span>
				<button class={quickActionClass(quickCheckState === 'all')} onclick={checkAllIncluded}>
					All
				</button>
				{#each presentLevels as level}
					<button
						class={quickActionClass(quickCheckState === String(level))}
						onclick={() => checkByLevel(level)}
					>
						{LEVEL_LABELS[level] ?? `Level ${level}`}
					</button>
				{/each}
				<button class={quickActionClass(quickCheckState === 'none')} onclick={clearChecked}>
					None
				</button>
			</div>

			<div class="flex flex-wrap items-center gap-1.5 text-[11px]">
				<button
					class="rounded-full bg-primary px-2.5 py-1 font-medium text-primary-foreground transition disabled:opacity-40"
					onclick={includeSelected}
					disabled={checked.size === 0 || busy}
				>
					Include Selected
				</button>
				<button
					class="rounded-full border border-sidebar-border px-2.5 py-1 font-medium text-sidebar-foreground transition hover:bg-sidebar-accent disabled:opacity-40"
					onclick={excludeSelected}
					disabled={checked.size === 0 || busy}
				>
					Exclude Selected
				</button>
				{#if excludedCount > 0}
					<button
						class="rounded-full px-2.5 py-1 font-medium text-primary/80 transition hover:bg-sidebar-accent hover:text-primary disabled:opacity-40"
						onclick={addBackAll}
						disabled={busy}
					>
						Add Back All
					</button>
				{/if}
			</div>

			<div class="flex flex-wrap items-center gap-y-1 text-[11px] text-muted-foreground/60">
				<span>{checkedDescription}</span>
				<span class="mx-1.5">·</span>
				<span>{includedCount} included</span>
				{#if excludedCount > 0}
					<span class="mx-1.5">·</span>
					<span>{excludedCount} excluded</span>
				{/if}
				{#if cardCount > 0}
					<span class="mx-1.5">·</span>
					<span class="tabular-nums">est. {quantify(cardCount, 'card')}</span>
				{/if}
			</div>
		</div>
	{/if}

	<div class="flex-1 overflow-y-auto px-2 py-1.5">
		{#if $workspace.tree.length === 0}
			<div class="flex flex-col items-center gap-2 px-4 py-10 text-center">
				<div class="flex h-10 w-10 items-center justify-center rounded-xl bg-muted">
					<BookOpen class="size-4 text-muted-foreground" />
				</div>
				<p class="text-xs text-muted-foreground">No chapters detected yet</p>
			</div>
		{:else}
			{#each includedTree as node (node.id)}
				{@render chapterNode(node, 0, false)}
			{/each}

			{#if excludedCount > 0}
				<div class="mt-4">
					<button
						class="mx-1 flex w-[calc(100%-0.5rem)] items-center gap-2 rounded-xl border border-dashed border-sidebar-border/80 px-3 py-2 text-left text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground transition hover:bg-sidebar-accent"
						onclick={() => (excludedGroupCollapsed = !excludedGroupCollapsed)}
					>
						<ChevronRight
							class="sidebar-chevron size-3 {excludedGroupCollapsed ? '' : 'rotate-90'}"
						/>
						Others
						<span class="text-[10px] normal-case tracking-normal text-muted-foreground/70">
							{excludedCount} excluded
						</span>
					</button>

					{#if !excludedGroupCollapsed}
						<div class="mt-1">
							{#each excludedTree as node (node.id)}
								{@render chapterNode(node, 0, true)}
							{/each}
						</div>
					{/if}
				</div>
			{/if}
		{/if}
	</div>

	{#if flatChapters.length > 0}
		<div class="border-t border-sidebar-border px-4 py-2.5">
			<div class="flex items-center text-[10px] tabular-nums text-muted-foreground/50">
				<span>{quantify(flatChapters.length, 'item')}</span>
				<span class="mx-1">·</span>
				<span>{splitCount} extracted</span>
				{#if excludedCount > 0}
					<span class="mx-1">·</span>
					<span class="text-muted-foreground/40">{excludedCount} excluded</span>
				{/if}
			</div>
			<div class="mt-1.5 h-0.5 w-full overflow-hidden rounded-full bg-muted">
				<div
					class="h-full rounded-full bg-primary/60 transition-all"
					style="width: {flatChapters.length === 0 ? 0 : (includedCount / flatChapters.length) * 100}%"
				></div>
			</div>
		</div>
	{/if}
</aside>

{#snippet chapterNode(node: ChapterTreeNode, depth: number, inExcludedGroup: boolean)}
	{@const hasChildren = (node.children?.length ?? 0) > 0}
	{@const isCollapsed = collapsed.has(node.id)}
	{@const isSplit = node.status === 'split'}
	{@const isVerified = node.verification_status === 'verified'}
	{@const isMismatch = node.verification_status === 'mismatch'}
	{@const isActive = highlightedChapterId === node.id}
	{@const isSelected = $workspace.activeChapterId === node.id}
	{@const isExcluded = node.excluded}
	{@const isChecked = !inExcludedGroup && checked.has(node.id)}

	<div>
		<div
			class="sidebar-row group mx-1"
			data-active={isActive}
			data-selected={isChecked}
			data-current={isSelected}
			data-excluded={isExcluded}
			style="padding-left: {6 + depth * 14}px"
			onclick={() => activateChapter(node)}
			onkeydown={(event) => handleRowKeydown(event, node)}
			role="button"
			tabindex="0"
			title={isExcluded ? 'Excluded from the pipeline' : 'Open preview'}
		>
			{#if hasChildren}
				<button
					type="button"
					class="shrink-0 rounded-md p-0.5 hover:bg-sidebar-accent"
					onclick={(event) => {
						event.stopPropagation();
						toggleCollapse(node.id);
					}}
				>
					<ChevronRight
						class="sidebar-chevron size-3 text-sidebar-foreground/40 {isCollapsed ? '' : 'rotate-90'}"
					/>
				</button>
			{:else}
				<div class="w-4 shrink-0"></div>
			{/if}

			{#if inExcludedGroup}
				<button
					type="button"
					class="flex size-4 shrink-0 items-center justify-center rounded border border-sidebar-border text-primary transition hover:bg-primary/10"
					title="Add back to included"
					onclick={(event) => {
						event.stopPropagation();
						addBack(node.id);
					}}
				>
					<Plus class="size-2.5" />
				</button>
			{:else}
				<input
					type="checkbox"
					checked={isChecked}
					onclick={(event) => {
						event.stopPropagation();
						toggleChecked(node.id);
					}}
					class="size-3 rounded border-border cursor-pointer accent-primary"
					title={isChecked ? 'Remove from current batch action' : 'Add to current batch action'}
				/>
			{/if}

			{#if hasChildren}
				<FolderOpen
					class="size-3.5 shrink-0 {isExcluded ? 'text-muted-foreground/50' : LEVEL_ICON_COLOR[node.level] ?? 'text-muted-foreground'}"
				/>
			{:else}
				<File
					class="size-3.5 shrink-0 {isExcluded ? 'text-muted-foreground/50' : LEVEL_ICON_COLOR[node.level] ?? 'text-muted-foreground'}"
				/>
			{/if}

			<div class="flex min-w-0 flex-1 items-center gap-1.5">
				<span
					class="truncate text-xs {isExcluded
						? 'text-muted-foreground/60 italic'
						: isSelected
							? 'font-medium text-sidebar-foreground'
							: isActive
								? 'font-medium text-info'
							: isChecked
								? 'font-medium text-sidebar-foreground/85'
								: 'text-sidebar-foreground'}"
				>
					{node.title}
				</span>
				{#if isSplit && !isExcluded}
					<CheckCircle2 class="size-3 shrink-0 text-success/70" />
				{:else if isActive && !isSelected && !isExcluded}
					<span class="shrink-0 text-[9px] text-info">reading</span>
				{:else if isExcluded}
					<span class="shrink-0 text-[9px] text-muted-foreground/40">excluded</span>
				{/if}
				{#if isVerified && !isExcluded}
					<CheckCircle2 class="size-3 shrink-0 text-success" />
				{:else if isMismatch && !isExcluded}
					<AlertTriangle class="size-3 shrink-0 text-warning" />
				{/if}
			</div>

			{#if !isExcluded}
				<button
					type="button"
					title="Open chapter workspace"
					class="shrink-0 rounded-md p-1 transition-opacity duration-150 hover:bg-primary/10 {isSelected ? 'opacity-100' : 'opacity-0 group-hover:opacity-100 group-focus-within:opacity-100'}"
					onclick={(event) => {
						event.stopPropagation();
						goto(`/tb/books/${$workspace.book?.id}/chapter/${node.id}`);
					}}
				>
					<BookOpen class="size-3 text-primary/70" />
				</button>
				<button
					type="button"
					title="Open in cutter"
					class="shrink-0 rounded-md p-1 transition-opacity duration-150 hover:bg-primary/10 {isSelected ? 'opacity-100' : 'opacity-0 group-hover:opacity-100 group-focus-within:opacity-100'}"
					onclick={(event) => {
						event.stopPropagation();
						goto(
							`/tb/books/${$workspace.book?.id}/pdf-cutter?page=${node.start_page}&chapter=${encodeURIComponent(node.title)}`
						);
					}}
				>
					<Scissors class="size-3 text-primary/70" />
				</button>
			{/if}
		</div>

		{#if hasChildren && !isCollapsed}
			{#each node.children as child (child.id)}
				{@render chapterNode(child, depth + 1, inExcludedGroup)}
			{/each}
		{/if}
	</div>
{/snippet}
