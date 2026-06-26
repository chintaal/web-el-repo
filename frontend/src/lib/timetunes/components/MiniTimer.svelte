<script lang="ts">
	import { goto } from '$app/navigation';
	import { activeTimer } from '$lib/timetunes/stores/activeTimer.svelte.js';
	import { cn } from '$lib/utils.js';
	import Timer from '@lucide/svelte/icons/timer';
	import Circle from '@lucide/svelte/icons/circle';

	let visible = $derived(activeTimer.mode !== null);

	function navigateToTimer() {
		if (activeTimer.mode === 'pomodoro') goto('/timetunes/pomodoro');
		else goto('/timetunes');
	}
</script>

{#if visible}
	<button
		type="button"
		class={cn(
			'group flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-all',
			activeTimer.running
				? 'border-primary/30 bg-primary/10 text-primary shadow-[0_0_12px_oklch(from_var(--primary)_l_c_h_/_0.15)]'
				: 'border-border bg-muted/50 text-muted-foreground hover:bg-accent'
		)}
		onclick={navigateToTimer}
		title={activeTimer.description || activeTimer.label}
	>
		<span class="relative flex h-2 w-2">
			{#if activeTimer.running}
				<span
					class="absolute inline-flex h-full w-full animate-ping rounded-full opacity-60"
					style="background: {activeTimer.accentColor}"
				></span>
			{/if}
			<span
				class="relative inline-flex h-2 w-2 rounded-full"
				style="background: {activeTimer.accentColor}"
			></span>
		</span>
		<Timer class="h-3.5 w-3.5 opacity-70" />
		<span class="font-mono tabular-nums">{activeTimer.timeDisplay}</span>
		<span class="hidden max-w-[8rem] truncate text-muted-foreground sm:inline">
			{activeTimer.label}
		</span>
		{#if !activeTimer.running}
			<Circle class="h-2 w-2 fill-current opacity-40" />
		{/if}
	</button>
{/if}
