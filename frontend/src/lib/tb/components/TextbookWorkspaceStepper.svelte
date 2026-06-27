<script lang="ts">
	import { goto } from '$app/navigation';
	import {
		workspace,
		chapterList,
		splitProcessingUnitList,
		type PipelineStep
	} from '$lib/tb/stores/bookWorkspace';
	import { allCuts } from '$lib/tb/stores/cutStore';
	import { cn } from '$lib/utils.js';
	import Check from '@lucide/svelte/icons/check';
	import Search from '@lucide/svelte/icons/search';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Zap from '@lucide/svelte/icons/zap';
	import Package from '@lucide/svelte/icons/package';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	export type WorkspaceStepId = 'pipeline' | 'structure' | 'manual-cut' | 'auto-cut' | 'ankify';

	interface StepDef {
		id: WorkspaceStepId;
		label: string;
		desc: string;
		icon: typeof Search;
		href: (bookId: number) => string;
		pipelineStep?: PipelineStep;
	}

	interface Props {
		bookId: number;
		activeStep: WorkspaceStepId;
		compact?: boolean;
	}

	let { bookId, activeStep, compact = false }: Props = $props();

	const STEPS: StepDef[] = [
		{
			id: 'pipeline',
			label: 'Overview',
			desc: 'Guided pipeline',
			icon: Search,
			href: (id) => `/tb/books/${id}`,
			pipelineStep: 'detect'
		},
		{
			id: 'structure',
			label: 'Structure',
			desc: 'Chapter splitter',
			icon: Search,
			href: (id) => `/tb/books/${id}/chapter-splitter`,
			pipelineStep: 'detect'
		},
		{
			id: 'manual-cut',
			label: 'Manual Cut',
			desc: 'Cut & annotate',
			icon: Scissors,
			href: (id) => `/tb/manual-cutter/${id}`,
			pipelineStep: 'cuts'
		},
		{
			id: 'auto-cut',
			label: 'Auto-Cut',
			desc: 'AI detection',
			icon: Zap,
			href: (id) => `/tb/books/${id}/auto-cutter`,
			pipelineStep: 'auto-detect'
		},
		{
			id: 'ankify',
			label: 'Ankify',
			desc: 'Export deck',
			icon: Package,
			href: (id) => `/tb/books/${id}/anki-builder`,
			pipelineStep: 'export'
		}
	];

	const ORDER: Record<WorkspaceStepId, number> = {
		pipeline: 0,
		structure: 1,
		'manual-cut': 2,
		'auto-cut': 3,
		ankify: 4
	};

	let activeIndex = $derived(STEPS.findIndex((s) => s.id === activeStep));
	let nextStep = $derived(activeIndex >= 0 && activeIndex < STEPS.length - 1 ? STEPS[activeIndex + 1] : null);

	function isComplete(id: WorkspaceStepId): boolean {
		if (id === 'structure') return $chapterList.length > 0;
		if (id === 'manual-cut') return $allCuts.length > 0;
		if (id === 'auto-cut') return $allCuts.length > 0;
		if (id === 'ankify') return $splitProcessingUnitList.length > 0 && $allCuts.length > 0;
		if (id === 'pipeline') {
			return $chapterList.length > 0 || $allCuts.length > 0;
		}
		return ORDER[id] < ORDER[activeStep];
	}

	function goToStep(step: StepDef) {
		if (step.pipelineStep) {
			workspace.setStep(step.pipelineStep);
		}
		goto(step.href(bookId));
	}
</script>

<nav
	class="rounded-xl border border-border/70 bg-card/80 px-3 py-3 shadow-[var(--shadow-xs)] backdrop-blur-sm"
	aria-label="Textbook pipeline steps"
>
	<div class="nav-scroll flex items-center snap-x snap-mandatory scroll-px-3 overflow-x-auto">
		{#each STEPS as step, i (step.id)}
			{@const complete = isComplete(step.id)}
			{@const current = step.id === activeStep}
			{@const Icon = step.icon}

			<button
				type="button"
				class="group flex min-w-0 flex-1 snap-center flex-col items-center"
				onclick={() => goToStep(step)}
			>
				<div class="flex w-full items-center">
					{#if i > 0}
						<div
							class={cn(
								'h-0.5 min-w-3 flex-1 transition-colors duration-200 ease-out',
								complete || current ? 'bg-primary/70' : 'bg-border'
							)}
						></div>
					{:else}
						<div class="flex-1"></div>
					{/if}

					<div
						class={cn(
							'flex size-8 shrink-0 items-center justify-center rounded-full border-2 transition-all duration-200 ease-out',
							complete
								? 'border-primary bg-primary text-primary-foreground shadow-sm shadow-primary/20'
								: current
									? 'border-primary bg-primary/10 text-primary ring-4 ring-primary/10'
									: 'border-border bg-background text-muted-foreground group-hover:border-primary/40 group-hover:text-primary/60'
						)}
					>
						{#if complete && !current}
							<Check class="size-3.5" strokeWidth={2.5} />
						{:else}
							<Icon class="size-3.5" />
						{/if}
					</div>

					{#if i < STEPS.length - 1}
						<div
							class={cn(
								'h-0.5 min-w-3 flex-1 transition-colors duration-200 ease-out',
								complete ? 'bg-primary/70' : 'bg-border'
							)}
						></div>
					{:else}
						<div class="flex-1"></div>
					{/if}
				</div>

				{#if !compact}
					<div class="mt-1.5 px-1 text-center">
						<div
							class={cn(
								'text-[11px] font-semibold transition-colors',
								current
									? 'text-primary'
									: complete
										? 'text-foreground'
										: 'text-muted-foreground group-hover:text-foreground/70'
							)}
						>
							{step.label}
						</div>
						<div class="hidden text-[10px] text-muted-foreground sm:block">{step.desc}</div>
					</div>
				{/if}
			</button>
		{/each}
	</div>

	{#if nextStep && activeStep !== 'ankify'}
		<div class="mt-3 flex justify-end border-t border-border/60 pt-3">
			<button
				type="button"
				class="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-primary transition-colors duration-150 hover:bg-primary/10"
				onclick={() => goToStep(nextStep)}
			>
				Continue to {nextStep.label}
				<ChevronRight class="size-3.5" />
			</button>
		</div>
	{/if}
</nav>
