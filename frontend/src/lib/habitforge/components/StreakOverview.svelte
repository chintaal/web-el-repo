<script lang="ts">
	import type { Habit } from '$lib/habitforge/types.js';
	import { isCompletedToday, weeklyCompletionRate } from '$lib/habitforge/types.js';
	import ProgressRing from './ProgressRing.svelte';

	let { habits }: { habits: Habit[] } = $props();

	let completedToday = $derived(habits.filter((h) => isCompletedToday(h)).length);
	let todayProgress = $derived(habits.length ? Math.round((completedToday / habits.length) * 100) : 0);
	let bestStreak = $derived(Math.max(...habits.map((h) => h.streakCount), 0));
	let avgWeekly = $derived(
		habits.length
			? Math.round(habits.reduce((sum, h) => sum + weeklyCompletionRate(h), 0) / habits.length)
			: 0
	);

	const rings = $derived([
		{ progress: todayProgress, label: `${completedToday}/${habits.length}`, sublabel: 'Today', color: '#10b981' },
		{ progress: Math.min(bestStreak * 10, 100), label: String(bestStreak), sublabel: 'Best streak', color: '#f59e0b' },
		{ progress: avgWeekly, label: `${avgWeekly}%`, sublabel: 'Weekly avg', color: 'var(--primary)' }
	]);
</script>

<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
	<h2 class="mb-1 font-display text-sm font-semibold text-foreground">Activity rings</h2>
	<p class="mb-5 text-xs text-muted-foreground">Daily completion, streak momentum, and weekly consistency</p>

	<div class="flex flex-wrap items-center justify-center gap-6 sm:gap-10">
		{#each rings as ring, i (i)}
			<ProgressRing
				progress={ring.progress}
				size={112}
				strokeWidth={10}
				color={ring.color}
				label={ring.label}
				sublabel={ring.sublabel}
			/>
		{/each}
	</div>
</section>
