<script lang="ts">
	/**
	 * AnnotatePanel — Q/A region annotation as a studio sheet (region-annotate).
	 *
	 * Reuses the manual-cutter `CutAnnotator` (rectangle/polygon/triangle Q & A
	 * regions stored in Cut.extra_metadata.qa_regions). "Apply for export" converts
	 * annotated regions into front/back cuts. Parallel to the standalone manual-cutter
	 * route, which is left untouched.
	 */
	import { cutStore, allCuts } from '$lib/tb/stores/cutStore';
	import type { Cut } from '$lib/api/types';
	import { isCutFullyAnnotated } from '$lib/tb/types/manual-cutter';
	import { buildExportCutsFromRegions } from '$lib/tb/utils/manual-cutter-helpers';
	import { toast } from '$lib/stores/toast';
	import CutAnnotator from '$lib/tb/components/manual-cutter/CutAnnotator.svelte';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import PenLine from '@lucide/svelte/icons/pen-line';

	interface Props {
		bookId: number;
		open: boolean;
		onOpenChange?: (open: boolean) => void;
	}
	let { bookId, open = $bindable(), onOpenChange }: Props = $props();

	let cuts = $derived($allCuts);
	let annotatable = $derived(cuts.filter((c) => c.section_type !== 'exclude'));
	let annotatedCount = $derived(annotatable.filter(isCutFullyAnnotated).length);
	let index = $state(0);
	let applying = $state(false);

	function handleUpdateCut(cutId: number, updates: Partial<Cut>) {
		cutStore.updateCut(cutId, updates);
	}

	async function applyForExport() {
		if (applying) return;
		applying = true;
		try {
			for (const cut of annotatable) {
				if (!isCutFullyAnnotated(cut)) continue;
				const { frontUpdates, backCut } = buildExportCutsFromRegions(cut, bookId);
				if (Object.keys(frontUpdates).length > 0) cutStore.updateCut(cut.id, frontUpdates);
				if (backCut) await cutStore.createCut(backCut, 'manual-cutter');
			}
			await cutStore.flush();
			toast.success('Q/A regions applied — front/back cuts ready for export');
		} catch {
			toast.error('Failed to apply regions');
		} finally {
			applying = false;
		}
	}
</script>

<Dialog.Root bind:open {onOpenChange}>
	<Dialog.Content class="flex h-[90vh] max-w-5xl flex-col" showCloseButton>
		<Dialog.Header>
			<Dialog.Title class="flex items-center gap-2"><PenLine class="size-4" />Annotate Q/A regions</Dialog.Title>
			<Dialog.Description>
				Mark question and answer regions on each cut. {annotatedCount}/{annotatable.length} annotated.
			</Dialog.Description>
		</Dialog.Header>

		<div class="min-h-0 flex-1 overflow-y-auto">
			{#if annotatable.length === 0}
				<div class="flex h-full items-center justify-center text-sm text-muted-foreground">
					No cuts to annotate yet — draw some cuts first, or run auto-detect.
				</div>
			{:else}
				<CutAnnotator
					cuts={annotatable}
					{bookId}
					currentIndex={index}
					onIndexChange={(i) => (index = i)}
					onUpdateCut={handleUpdateCut}
				/>
			{/if}
		</div>

		<Dialog.Footer>
			<Button variant="outline" onclick={() => (open = false)}>Done</Button>
			<Button onclick={applyForExport} disabled={applying || annotatedCount === 0} class="gap-2">
				{#if applying}<Loader2 class="size-4 animate-spin" />{/if}
				Apply regions for export
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>
