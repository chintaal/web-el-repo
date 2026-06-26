<script lang="ts">
	import type { Habit } from '$lib/habitforge/types.js';
	import {
		calculateMomentumScore,
		getStreakMilestone,
		isCompletedToday,
		weeklyCompletionRate
	} from '$lib/habitforge/types.js';
	import ProgressRing from './ProgressRing.svelte';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import { cn } from '$lib/utils.js';
	import Check from '@lucide/svelte/icons/check';
	import Flame from '@lucide/svelte/icons/flame';

	let {
		habit,
		onToggle,
		onSelect
	}: {
		habit: Habit;
		onToggle: (id: number) => void;
		onSelect?: (habit: Habit) => void;
	} = $props();

	let doneToday = $derived(isCompletedToday(habit));
	let momentum = $derived(calculateMomentumScore(habit));
	let weeklyRate = $derived(weeklyCompletionRate(habit));
	let milestone = $derived(getStreakMilestone(habit.streakCount));
</script>

<article
	class={cn(
		'group rounded-xl border bg-card p-4 shadow-[var(--shadow-xs)] transition-all hover:shadow-md',
		doneToday ? 'border-emerald-500/30 bg-emerald-500/5' : 'border-border'
	)}
>
	<div class="flex items-start gap-4">
		<ProgressRing
			progress={weeklyRate}
			size={80}
			strokeWidth={7}
			color={doneToday ? '#10b981' : 'var(--primary)'}
			label="{weeklyRate}%"
			sublabel="week"
		/>

		<div class="min-w-0 flex-1">
			<div class="flex items-start justify-between gap-2">
				<div class="min-w-0">
					<h3 class="truncate font-display text-base font-semibold text-foreground">{habit.name}</h3>
					<p class="mt-0.5 line-clamp-2 text-sm text-muted-foreground">{habit.description}</p>
				</div>

				<Button
					variant={doneToday ? 'default' : 'outline'}
					size="icon"
					class={cn('h-9 w-9 shrink-0 rounded-full', doneToday && 'bg-emerald-600 hover:bg-emerald-600/90')}
					onclick={() => onToggle(habit.id)}
					aria-label={doneToday ? 'Mark incomplete' : 'Mark complete'}
				>
					<Check class="h-4 w-4" />
				</Button>
			</div>

			<div class="mt-3 flex flex-wrap items-center gap-2">
				<Badge variant="secondary" class="gap-1 font-medium">
					<Flame class="h-3 w-3 text-amber-500" />
					{habit.streakCount} day streak
				</Badge>

				{#if milestone}
					<Badge variant={milestone.variant}>{milestone.label}</Badge>
				{/if}

				<span class="text-xs text-muted-foreground">Momentum {momentum}%</span>
			</div>

			<div class="mt-3 h-1.5 overflow-hidden rounded-full bg-muted">
				<div
					class="h-full rounded-full bg-gradient-to-r from-primary/70 to-primary transition-all duration-500"
					style="width: {momentum}%"
				></div>
			</div>

			{#if onSelect}
				<button
					type="button"
					class="mt-3 text-xs font-medium text-primary opacity-0 transition-opacity group-hover:opacity-100"
					onclick={() => onSelect(habit)}
				>
					View habit loop →
				</button>
			{/if}
		</div>
	</div>
</article>
