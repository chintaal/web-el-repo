<script lang="ts">
	/**
	 * StructurePanel — left panel. Two sections behind a small tab switch:
	 *   • Structure — the chapter tree (jump the canvas to a chapter)
	 *   • Cuts — the harvested CutsNavigator (searchable cut list + bulk actions)
	 */
	import type { Cut } from '$lib/api/types';
	import { chapterList, inclusionMap } from '$lib/tb/stores/bookWorkspace';
	import CutsNavigator from '$lib/tb/components/ankify/CutsNavigator.svelte';
	import Network from '@lucide/svelte/icons/network';
	import Layers from '@lucide/svelte/icons/layers';

	interface Props {
		bookId: number;
		cuts: Cut[];
		selectedIds: Set<number>;
		onSelectCut: (cut: Cut) => void;
		onScrollToCut: (cut: Cut) => void;
		onScrollToPage: (page: number) => void;
		onBatchDelete: () => void;
		onBatchSetType: (type: 'front' | 'back' | 'exclude') => void;
		onDeselectAll: () => void;
	}

	let {
		bookId,
		cuts,
		selectedIds,
		onSelectCut,
		onScrollToCut,
		onScrollToPage,
		onBatchDelete,
		onBatchSetType,
		onDeselectAll
	}: Props = $props();

	let section = $state<'structure' | 'cuts'>('cuts');
</script>

<div class="flex h-full flex-col">
	<!-- Section switch -->
	<div class="flex shrink-0 gap-1 border-b p-1.5">
		<button
			type="button"
			class="flex flex-1 items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium transition-colors duration-150 {section ===
			'structure'
				? 'bg-accent text-foreground shadow-sm'
				: 'text-muted-foreground hover:bg-accent/50'}"
			onclick={() => (section = 'structure')}
		>
			<Network class="size-3.5" />Structure
		</button>
		<button
			type="button"
			class="flex flex-1 items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium transition-colors duration-150 {section ===
			'cuts'
				? 'bg-accent text-foreground shadow-sm'
				: 'text-muted-foreground hover:bg-accent/50'}"
			onclick={() => (section = 'cuts')}
		>
			<Layers class="size-3.5" />Cuts
		</button>
	</div>

	<div class="min-h-0 flex-1 overflow-y-auto">
		{#if section === 'structure'}
			{#if $chapterList.length === 0}
				<p class="p-4 text-xs text-muted-foreground">
					No chapters detected yet. Open Run (press R) → Detect chapters to build structure.
				</p>
			{:else}
				<ul class="p-1.5">
					{#each $chapterList as ch (ch.id)}
						{@const meta = $inclusionMap[ch.id]}
						<li>
							<button
								type="button"
								class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs transition-colors duration-150 hover:bg-accent {meta?.excluded
									? 'opacity-45'
									: ''}"
								style="padding-left: {8 + (ch.level ?? 0) * 12}px"
								onclick={() => onScrollToPage(ch.start_page)}
								title="Pages {ch.start_page}–{ch.end_page}"
							>
								<span
									class="size-1.5 shrink-0 rounded-full {meta?.excluded
										? 'bg-muted-foreground/40'
										: meta?.split
											? 'bg-success'
											: 'bg-primary'}"
								></span>
								<span class="truncate">{ch.title}</span>
								<span class="ml-auto shrink-0 font-mono text-[10px] text-muted-foreground/60"
									>{ch.start_page}</span
								>
							</button>
						</li>
					{/each}
				</ul>
			{/if}
		{:else}
			<CutsNavigator
				{cuts}
				{bookId}
				{selectedIds}
				{onSelectCut}
				{onScrollToCut}
				{onBatchDelete}
				{onBatchSetType}
				{onDeselectAll}
			/>
		{/if}
	</div>
</div>
