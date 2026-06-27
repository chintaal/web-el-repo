<script lang="ts">
	import {
		workspace,
		chapterList,
		splitProcessingUnitList,
		type PipelineStep
	} from '$lib/tb/stores/bookWorkspace';
	import { allCuts } from '$lib/tb/stores/cutStore';
	import Check from '@lucide/svelte/icons/check';
	import Search from '@lucide/svelte/icons/search';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Layers from '@lucide/svelte/icons/layers';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Package from '@lucide/svelte/icons/package';

	interface Props {
		onStepClick?: (step: PipelineStep) => void;
	}

	let { onStepClick }: Props = $props();

	const STEPS: { id: PipelineStep; label: string; desc: string; icon: typeof Search }[] = [
		{ id: 'detect', label: 'Detect', desc: 'Find chapters', icon: Search },
		{ id: 'split', label: 'Split', desc: 'Extract PDFs', icon: Scissors },
		{ id: 'cuts', label: 'Cuts', desc: 'Review & edit', icon: Layers },
		{ id: 'auto-detect', label: 'Auto-cut', desc: 'AI detection', icon: Sparkles },
		{ id: 'export', label: 'Export', desc: 'Anki deck', icon: Package }
	];

	const ORDER: Record<PipelineStep, number> = {
		detect: 0,
		split: 1,
		cuts: 2,
		'auto-detect': 3,
		export: 4
	};

	// Data-driven completion: check actual workspace state, not just step order.
	function isComplete(id: PipelineStep) {
		if (id === 'detect') return $chapterList.length > 0;
		if (id === 'split') return $splitProcessingUnitList.length > 0;
		if (id === 'cuts') return $allCuts.length > 0;
		// auto-detect and export don't have intrinsic completion
		return ORDER[id] < ORDER[$workspace.pipelineStep];
	}

	function isCurrent(id: PipelineStep) {
		return id === $workspace.pipelineStep;
	}
</script>

<div class="flex w-full items-center overflow-x-auto py-2 px-1">
	{#each STEPS as step, i (step.id)}
		{@const complete = isComplete(step.id)}
		{@const current = isCurrent(step.id)}
		{@const Icon = step.icon}

		<button
			type="button"
			class="group flex min-w-0 flex-1 flex-col items-center"
			onclick={() => onStepClick?.(step.id)}
		>
			<!-- Connector + circle row -->
			<div class="flex w-full items-center">
				<!-- Left connector -->
				{#if i > 0}
					<div
						class="h-0.5 min-w-3 flex-1 transition-colors duration-300 {complete || current
							? 'bg-primary/70'
							: 'bg-border'}"
					></div>
				{:else}
					<div class="flex-1"></div>
				{/if}

				<!-- Step circle -->
				<div
					class="flex size-9 shrink-0 items-center justify-center rounded-full border-2 transition-all duration-300
						{complete
						? 'border-primary bg-primary text-primary-foreground shadow-sm shadow-primary/20'
						: current
							? 'border-primary bg-primary/10 text-primary ring-4 ring-primary/10'
							: 'border-border bg-background text-muted-foreground group-hover:border-primary/40 group-hover:text-primary/60'}"
				>
					{#if complete}
						<Check class="size-4" strokeWidth={2.5} />
					{:else}
						<Icon class="size-4" />
					{/if}
				</div>

				<!-- Right connector -->
				{#if i < STEPS.length - 1}
					<div class="h-0.5 min-w-3 flex-1 transition-colors duration-300 {complete ? 'bg-primary/70' : 'bg-border'}"></div>
				{:else}
					<div class="flex-1"></div>
				{/if}
			</div>

			<!-- Labels -->
			<div class="mt-2 px-1 text-center">
				<div
					class="text-xs font-semibold transition-colors {current
						? 'text-primary'
						: complete
							? 'text-foreground'
							: 'text-muted-foreground group-hover:text-foreground/70'}"
				>
					{step.label}
				</div>
				<div class="hidden text-[10px] text-muted-foreground sm:block">{step.desc}</div>
			</div>
		</button>
	{/each}
</div>
