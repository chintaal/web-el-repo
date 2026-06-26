<script lang="ts">
	import Flame from '@lucide/svelte/icons/flame';
	import Trophy from '@lucide/svelte/icons/trophy';
	import Calendar from '@lucide/svelte/icons/calendar';

	let {
		currentStreak,
		longestStreak,
		activeDaysThisMonth
	}: {
		currentStreak: number;
		longestStreak: number;
		activeDaysThisMonth: number;
	} = $props();
</script>

<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
	<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
		<div class="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
			<Flame class="h-3.5 w-3.5 text-amber-500" />
			Current streak
		</div>
		<p class="font-display text-3xl font-bold text-foreground">{currentStreak}</p>
		<p class="mt-1 text-xs text-muted-foreground">consecutive days tracked</p>
	</div>

	<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
		<div class="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
			<Trophy class="h-3.5 w-3.5 text-primary" />
			Best streak
		</div>
		<p class="font-display text-3xl font-bold text-foreground">{longestStreak}</p>
		<p class="mt-1 text-xs text-muted-foreground">personal record</p>
	</div>

	<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
		<div class="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
			<Calendar class="h-3.5 w-3.5 text-emerald-500" />
			This month
		</div>
		<p class="font-display text-3xl font-bold text-foreground">{activeDaysThisMonth}</p>
		<p class="mt-1 text-xs text-muted-foreground">active days</p>
	</div>
</div>
