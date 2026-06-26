<script lang="ts">
	import type { Cut } from '$lib/api/types';
	import { apiClient } from '$lib/api/client';
	import type { ManualCutterQaRegions } from '$lib/tb/types/manual-cutter';
	import { getManualCutterMeta, isCutFullyAnnotated, mergeManualCutterMeta } from '$lib/tb/types/manual-cutter';
	import RegionCanvas from './RegionCanvas.svelte';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Check from '@lucide/svelte/icons/check';

	interface Props {
		cuts: Cut[];
		bookId: number;
		currentIndex: number;
		onIndexChange: (index: number) => void;
		onUpdateCut: (cutId: number, updates: Partial<Cut>) => void;
	}

	let { cuts, bookId, currentIndex, onIndexChange, onUpdateCut }: Props = $props();

	let manualCuts = $derived(cuts.filter((c) => c.section_type !== 'exclude'));
	let currentCut = $derived(manualCuts[currentIndex] ?? null);

	let regions = $derived.by((): ManualCutterQaRegions => {
		const meta = currentCut ? getManualCutterMeta(currentCut) : null;
		return meta?.qa_regions ?? {};
	});

	let annotatedCount = $derived(manualCuts.filter(isCutFullyAnnotated).length);

	function saveRegions(next: ManualCutterQaRegions) {
		if (!currentCut) return;
		const complete = !!next.question && !!next.answer;
		onUpdateCut(currentCut.id, {
			extra_metadata: mergeManualCutterMeta(currentCut, {
				qa_regions: next,
				annotation_complete: complete
			})
		});
	}

	function goPrev() {
		if (currentIndex > 0) onIndexChange(currentIndex - 1);
	}

	function goNext() {
		if (currentIndex < manualCuts.length - 1) onIndexChange(currentIndex + 1);
	}
</script>

<div class="space-y-4">
	<div class="flex items-center justify-between gap-4">
		<div>
			<h2 class="text-lg font-semibold">Annotate Q/A Regions</h2>
			<p class="text-sm text-muted-foreground">
				Mark question and answer areas on each cut. {annotatedCount}/{manualCuts.length} complete.
			</p>
		</div>
		<div class="flex items-center gap-2">
			<Button variant="outline" size="sm" onclick={goPrev} disabled={currentIndex === 0}>
				<ChevronLeft class="size-4" />
			</Button>
			<span class="text-sm tabular-nums text-muted-foreground">
				{currentIndex + 1} / {manualCuts.length}
			</span>
			<Button
				variant="outline"
				size="sm"
				onclick={goNext}
				disabled={currentIndex >= manualCuts.length - 1}
			>
				<ChevronRight class="size-4" />
			</Button>
		</div>
	</div>

	{#if !currentCut}
		<p class="py-12 text-center text-sm text-muted-foreground">No cuts to annotate. Go back and cut pages first.</p>
	{:else}
		<div class="flex items-center gap-2">
			<Badge variant="secondary">Page {currentCut.page_number}</Badge>
			{#if isCutFullyAnnotated(currentCut)}
				<Badge class="gap-1 bg-success/15 text-success hover:bg-success/20">
					<Check class="size-3" /> Complete
				</Badge>
			{:else}
				<Badge variant="outline" class="text-muted-foreground">Incomplete</Badge>
			{/if}
		</div>

		<RegionCanvas
			imageUrl={apiClient.getCutImageURL(bookId, currentCut.id)}
			{regions}
			onRegionsChange={saveRegions}
		/>

		<!-- Thumbnail strip -->
		<div class="flex gap-2 overflow-x-auto pb-2">
			{#each manualCuts as cut, i (cut.id)}
				<button
					type="button"
					class="relative shrink-0 overflow-hidden rounded-md border-2 transition-all {i === currentIndex
						? 'border-primary ring-2 ring-primary/20'
						: 'border-border hover:border-primary/40'}"
					onclick={() => onIndexChange(i)}
				>
					<img
						src={apiClient.getCutImageURL(bookId, cut.id)}
						alt="Cut {i + 1}"
						class="h-14 w-20 object-cover"
						loading="lazy"
					/>
					{#if isCutFullyAnnotated(cut)}
						<span
							class="absolute right-0.5 top-0.5 flex size-4 items-center justify-center rounded-full bg-success text-[8px] text-white"
						>
							<Check class="size-2.5" />
						</span>
					{/if}
				</button>
			{/each}
		</div>
	{/if}
</div>
