<script lang="ts">
	/**
	 * /books/[id] workspace route — pipeline dashboard.
	 *
	 * Thin orchestrator: routes to the active pipeline step component.
	 * Sidebar and header are provided by the shared +layout.svelte.
	 */
	import type { PageData } from './$types';
	import { workspace } from '$lib/tb/stores/bookWorkspace';
	import PipelinePanel from '$lib/tb/components/PipelinePanel.svelte';
	import DetectStep from '$lib/tb/components/pipeline/DetectStep.svelte';
	import SplitStep from '$lib/tb/components/pipeline/SplitStep.svelte';
	import CutsStep from '$lib/tb/components/pipeline/CutsStep.svelte';
	import AutoDetectStep from '$lib/tb/components/pipeline/AutoDetectStep.svelte';
	import ExportStep from '$lib/tb/components/pipeline/ExportStep.svelte';

	let { data } = $props<{ data: PageData }>();
</script>

<!-- Pipeline steps sub-header -->
<div class="border-b bg-muted/30 px-6 py-3">
	<div class="mx-auto max-w-4xl">
		<PipelinePanel onStepClick={(step) => workspace.setStep(step)} />
	</div>
</div>

<!-- Step content — each step is a self-contained component -->
<main class="mx-auto max-w-4xl px-6 py-8">
	{#if $workspace.pipelineStep === 'detect'}
		<DetectStep bookId={data.bookId} />
	{:else if $workspace.pipelineStep === 'split'}
		<SplitStep bookId={data.bookId} />
	{:else if $workspace.pipelineStep === 'cuts'}
		<CutsStep bookId={data.bookId} />
	{:else if $workspace.pipelineStep === 'auto-detect'}
		<AutoDetectStep bookId={data.bookId} />
	{:else if $workspace.pipelineStep === 'export'}
		<ExportStep bookId={data.bookId} />
	{/if}
</main>
