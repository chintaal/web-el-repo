<script lang="ts">
	/**
	 * InspectorPanel — right panel, context-sensitive.
	 *
	 * When a cut is selected: the harvested CutEditor + LiveCardPreview.
	 * Otherwise: an empty-state hint. Tool/run settings dock here in later phases.
	 */
	import type { Cut } from '$lib/api/types';
	import CutEditor from '$lib/tb/components/ankify/CutEditor.svelte';
	import LiveCardPreview from '$lib/tb/components/ankify/LiveCardPreview.svelte';
	import MousePointer2 from '@lucide/svelte/icons/mouse-pointer-2';

	interface Props {
		cut: Cut | null;
		pairedCut?: Cut | null;
		bookId: number;
		onUpdateCut: (cutId: number, updates: Partial<Cut>) => void;
		onDeleteCut: (cutId: number) => void;
		onDuplicateCut: (cut: Cut) => void;
		onClose: () => void;
	}

	let {
		cut,
		pairedCut = null,
		bookId,
		onUpdateCut,
		onDeleteCut,
		onDuplicateCut,
		onClose
	}: Props = $props();
</script>

<div class="flex h-full flex-col overflow-y-auto">
	{#if cut}
		<CutEditor {cut} {onUpdateCut} {onDeleteCut} {onDuplicateCut} {onClose} />
		<LiveCardPreview {cut} {pairedCut} {bookId} />
	{:else}
		<div class="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
			<MousePointer2 class="size-8 text-muted-foreground/40" />
			<p class="text-sm font-medium text-foreground">Nothing selected</p>
			<p class="text-xs text-muted-foreground">
				Select a cut to edit its question, answer, and tags — or use the Draw tool to add one.
			</p>
		</div>
	{/if}
</div>
