<script lang="ts">
	import { cn } from '$lib/utils.js';

	let {
		progress,
		size = 72,
		strokeWidth = 6,
		color = 'var(--primary)',
		trackColor = 'var(--border)',
		label,
		sublabel
	}: {
		progress: number;
		size?: number;
		strokeWidth?: number;
		color?: string;
		trackColor?: string;
		label?: string;
		sublabel?: string;
	} = $props();

	const clamped = $derived(Math.min(100, Math.max(0, progress)));
	const radius = $derived((size - strokeWidth) / 2);
	const circumference = $derived(2 * Math.PI * radius);
	const offset = $derived(circumference - (circumference * clamped) / 100);
</script>

<div class="relative inline-flex items-center justify-center" style="width: {size}px; height: {size}px;">
	<svg class="-rotate-90" width={size} height={size} viewBox="0 0 {size} {size}" aria-hidden="true">
		<circle
			cx={size / 2}
			cy={size / 2}
			r={radius}
			fill="none"
			stroke={trackColor}
			stroke-width={strokeWidth}
		/>
		<circle
			cx={size / 2}
			cy={size / 2}
			r={radius}
			fill="none"
			stroke={color}
			stroke-width={strokeWidth}
			stroke-linecap="round"
			stroke-dasharray={circumference}
			stroke-dashoffset={offset}
			class="transition-[stroke-dashoffset] duration-500 ease-out"
		/>
	</svg>
	<div class="absolute inset-0 flex flex-col items-center justify-center text-center">
		{#if label}
			<span class={cn('font-bold tabular-nums text-foreground', size >= 96 ? 'text-2xl' : 'text-sm')}>
				{label}
			</span>
		{/if}
		{#if sublabel}
			<span class="text-[10px] uppercase tracking-wide text-muted-foreground">{sublabel}</span>
		{/if}
	</div>
</div>
