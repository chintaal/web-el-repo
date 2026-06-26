<script lang="ts">
	import { cn } from '$lib/utils.js';

	type DayCell = {
		date: Date;
		minutes: number;
	};

	let {
		days,
		goalMinutes = 480
	}: {
		days: DayCell[];
		goalMinutes?: number;
	} = $props();

	function intensity(minutes: number): string {
		if (minutes <= 0) return 'bg-muted/40';
		const ratio = Math.min(minutes / goalMinutes, 1);
		if (ratio < 0.25) return 'bg-amber-200/80 dark:bg-amber-900/40';
		if (ratio < 0.5) return 'bg-amber-400/80 dark:bg-amber-700/60';
		if (ratio < 0.75) return 'bg-amber-500/90 dark:bg-amber-600/70';
		return 'bg-amber-600 dark:bg-amber-500';
	}

	let maxMinutes = $derived(Math.max(...days.map((d) => d.minutes), 1));
</script>

<div class="space-y-3">
	<div class="flex flex-wrap gap-1">
		{#each days as day (day.date.toISOString())}
			<div
				class="group relative"
				title="{day.date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })} — {Math.round(day.minutes)} min"
			>
				<div
					class={cn(
						'h-8 w-8 rounded-md border border-border/40 transition-transform hover:scale-110',
						intensity(day.minutes)
					)}
				></div>
				<span class="pointer-events-none absolute -bottom-5 left-1/2 hidden -translate-x-1/2 text-[9px] text-muted-foreground group-hover:block">
					{day.date.getDate()}
				</span>
			</div>
		{/each}
	</div>

	<div class="flex items-center justify-between text-xs text-muted-foreground">
		<span>Less</span>
		<div class="flex gap-1">
			<div class="h-3 w-3 rounded-sm bg-muted/40"></div>
			<div class="h-3 w-3 rounded-sm bg-amber-200/80 dark:bg-amber-900/40"></div>
			<div class="h-3 w-3 rounded-sm bg-amber-400/80 dark:bg-amber-700/60"></div>
			<div class="h-3 w-3 rounded-sm bg-amber-500/90 dark:bg-amber-600/70"></div>
			<div class="h-3 w-3 rounded-sm bg-amber-600 dark:bg-amber-500"></div>
		</div>
		<span>More · max {Math.round(maxMinutes)}m</span>
	</div>
</div>
