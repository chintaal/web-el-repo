<script lang="ts">
	/**
	 * CutsNavigator — left panel showing a searchable, filterable list of all cuts.
	 *
	 * Features:
	 * - Search by label/text
	 * - Filter by section type (All / Front / Back / Exclude)
	 * - Multi-select via checkboxes (syncs with editorStore)
	 * - Progress bar: N front · N back · N exclude → N cards
	 * - Bulk action bar when multiple selected
	 */
	import type { Cut } from '$lib/api/types';
	import { editorStore } from '$lib/tb/stores/editorStore';
	import CutListItem from './CutListItem.svelte';
	import BulkActionBar from './BulkActionBar.svelte';
	import Search from '@lucide/svelte/icons/search';
	import X from '@lucide/svelte/icons/x';

	interface Props {
		cuts: Cut[];
		bookId: number;
		selectedIds: Set<number>;
		onSelectCut?: (cut: Cut) => void;
		onScrollToCut?: (cut: Cut) => void;
		onBatchDelete?: () => void;
		onBatchSetType?: (type: 'front' | 'back' | 'exclude') => void;
		onDeselectAll?: () => void;
	}

	let {
		cuts,
		bookId,
		selectedIds,
		onSelectCut,
		onScrollToCut,
		onBatchDelete,
		onBatchSetType,
		onDeselectAll,
	}: Props = $props();

	let searchQuery = $state('');
	let filterType = $state<'all' | 'front' | 'back' | 'exclude'>('all');
	let searchInput = $state<HTMLInputElement | null>(null);

	// Sort cuts by page then section_order
	let sortedCuts = $derived(
		[...cuts].sort((a, b) => {
			if (a.page_number !== b.page_number) return a.page_number - b.page_number;
			return a.section_order - b.section_order;
		})
	);

	// Apply filters
	let filteredCuts = $derived.by(() => {
		let result = sortedCuts;

		if (filterType !== 'all') {
			result = result.filter((c) => c.section_type === filterType);
		}

		if (searchQuery.trim()) {
			const q = searchQuery.toLowerCase();
			result = result.filter(
				(c) =>
					(c.label ?? '').toLowerCase().includes(q) ||
					(c.front_text ?? '').toLowerCase().includes(q) ||
					(c.back_text ?? '').toLowerCase().includes(q) ||
					(c.tags ?? '').toLowerCase().includes(q) ||
					`p${c.page_number}`.includes(q)
			);
		}

		return result;
	});

	// Stats
	let stats = $derived({
		front: cuts.filter((c) => c.section_type === 'front').length,
		back: cuts.filter((c) => c.section_type === 'back').length,
		exclude: cuts.filter((c) => c.section_type === 'exclude').length,
		total: cuts.length,
	});
	let cardCount = $derived(Math.min(stats.front, stats.back));

	function handleSelectCut(cut: Cut) {
		onSelectCut?.(cut);
		onScrollToCut?.(cut);
	}

	function handleToggleCheck(cut: Cut) {
		editorStore.selectCut(cut.id, true); // addToSelection=true toggles
	}

	export function focusSearch() {
		searchInput?.focus();
	}

	const filterOptions: { value: typeof filterType; label: string; count: number }[] = $derived([
		{ value: 'all', label: 'All', count: stats.total },
		{ value: 'front', label: 'Q', count: stats.front },
		{ value: 'back', label: 'A', count: stats.back },
		{ value: 'exclude', label: '✕', count: stats.exclude },
	]);
</script>

<div class="flex h-full flex-col">
	<!-- Header -->
	<div class="flex-shrink-0 border-b px-3 py-2.5">
		<div class="flex items-center justify-between mb-2">
			<h2 class="text-xs font-bold uppercase tracking-wider text-muted-foreground">Cuts</h2>
			<span class="text-[10px] font-medium text-muted-foreground">
				{cardCount} card{cardCount !== 1 ? 's' : ''}
			</span>
		</div>

		<!-- Search -->
		<div class="relative">
			<Search class="absolute left-2.5 top-1/2 -translate-y-1/2 size-3.5 text-muted-foreground" />
			<input
				bind:this={searchInput}
				bind:value={searchQuery}
				type="text"
				placeholder="Search cuts..."
				class="w-full rounded-md border bg-background py-1.5 pl-8 pr-7 text-xs placeholder:text-muted-foreground/60 focus:outline-none focus:ring-1 focus:ring-primary/40"
			/>
			{#if searchQuery}
				<button
					type="button"
					class="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
					onclick={() => (searchQuery = '')}
				>
					<X class="size-3" />
				</button>
			{/if}
		</div>

		<!-- Filter pills -->
		<div class="mt-2 flex gap-1">
			{#each filterOptions as opt}
				<button
					type="button"
					class="rounded-full px-2 py-0.5 text-[10px] font-medium transition-colors
						{filterType === opt.value
							? 'bg-primary text-primary-foreground'
							: 'bg-muted text-muted-foreground hover:bg-muted/80'}"
					onclick={() => (filterType = opt.value)}
				>
					{opt.label}
					<span class="ml-0.5 opacity-70">{opt.count}</span>
				</button>
			{/each}
		</div>

		<!-- Stat bar -->
		{#if stats.total > 0}
			<div class="mt-2 flex h-1.5 w-full overflow-hidden rounded-full bg-muted">
				{#if stats.front > 0}
					<div class="bg-primary transition-all" style="width: {(stats.front / stats.total) * 100}%"></div>
				{/if}
				{#if stats.back > 0}
					<div class="bg-success transition-all" style="width: {(stats.back / stats.total) * 100}%"></div>
				{/if}
				{#if stats.exclude > 0}
					<div class="bg-destructive/60 transition-all" style="width: {(stats.exclude / stats.total) * 100}%"></div>
				{/if}
			</div>
		{/if}
	</div>

	<!-- Bulk action bar -->
	{#if selectedIds.size > 1}
		<div class="flex-shrink-0 border-b px-3 py-1.5">
			<BulkActionBar
				selectedCount={selectedIds.size}
				{onBatchDelete}
				{onBatchSetType}
				{onDeselectAll}
			/>
		</div>
	{/if}

	<!-- Cut list -->
	<div class="flex-1 overflow-y-auto px-1 py-1 scrollbar-thin scrollbar-thumb-muted-foreground/20 scrollbar-track-transparent">
		{#if filteredCuts.length === 0}
			<div class="flex flex-col items-center justify-center py-8 text-center">
				<p class="text-xs text-muted-foreground">
					{searchQuery ? 'No matching cuts' : 'No cuts yet'}
				</p>
				{#if searchQuery}
					<button
						type="button"
						class="mt-1 text-[10px] text-primary hover:underline"
						onclick={() => (searchQuery = '')}
					>
						Clear search
					</button>
				{/if}
			</div>
		{:else}
			{#each filteredCuts as cut (cut.id)}
				<CutListItem
					{cut}
					{bookId}
					selected={selectedIds.has(cut.id) && selectedIds.size === 1}
					checked={selectedIds.has(cut.id)}
					onSelect={handleSelectCut}
					onToggleCheck={handleToggleCheck}
				/>
			{/each}
		{/if}
	</div>
</div>
