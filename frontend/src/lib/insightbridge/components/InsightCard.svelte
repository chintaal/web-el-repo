<script lang="ts">
	import { cn } from '$lib/utils.js';
	import type { Component } from 'svelte';
	import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
	import TrendingUp from '@lucide/svelte/icons/trending-up';
	import TrendingDown from '@lucide/svelte/icons/trending-down';
	import Minus from '@lucide/svelte/icons/minus';

	export interface InsightCardData {
		id: string;
		app: string;
		appColor: string;
		title: string;
		summary: string;
		metric?: string;
		metricLabel?: string;
		trend?: 'up' | 'down' | 'flat';
		trendValue?: string;
		href?: string;
		icon: Component;
	}

	interface Props {
		insight: InsightCardData;
		onclick?: () => void;
	}

	let { insight, onclick }: Props = $props();
</script>

<button
	type="button"
	class={cn(
		'group relative flex w-full flex-col overflow-hidden rounded-xl border border-border bg-card text-left',
		'shadow-[var(--shadow-xs)] transition-all duration-200',
		'hover:-translate-y-px hover:border-border/80 hover:shadow-[var(--shadow-md)]',
		'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-offset-2'
	)}
	{onclick}
>
	<div class="absolute inset-x-0 top-0 h-0.5 opacity-80" style="background: {insight.appColor}"></div>

	<div class="flex flex-1 flex-col gap-4 p-4 pt-5">
		<div class="flex items-start justify-between gap-3">
			<div class="flex items-center gap-2.5">
				<span
					class="inline-flex size-9 shrink-0 items-center justify-center rounded-xl text-white"
					style="background: linear-gradient(135deg, {insight.appColor}, color-mix(in oklch, {insight.appColor} 70%, black))"
				>
					<insight.icon class="size-4" />
				</span>
				<div>
					<p class="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{insight.app}</p>
					<h3 class="text-sm font-semibold leading-snug text-foreground">{insight.title}</h3>
				</div>
			</div>
			<ArrowUpRight
				class="size-3.5 shrink-0 text-muted-foreground/30 transition-all group-hover:text-muted-foreground/70 group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
			/>
		</div>

		<p class="text-xs leading-relaxed text-muted-foreground">{insight.summary}</p>

		{#if insight.metric}
			<div class="mt-auto flex items-end justify-between gap-3 border-t border-border/60 pt-3">
				<div>
					<p class="font-display text-xl font-bold tabular-nums text-foreground">{insight.metric}</p>
					{#if insight.metricLabel}
						<p class="text-[11px] text-muted-foreground">{insight.metricLabel}</p>
					{/if}
				</div>
				{#if insight.trend && insight.trendValue}
					<span
						class={cn(
							'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium',
							insight.trend === 'up' && 'bg-success/10 text-success',
							insight.trend === 'down' && 'bg-destructive/10 text-destructive',
							insight.trend === 'flat' && 'bg-muted text-muted-foreground'
						)}
					>
						{#if insight.trend === 'up'}
							<TrendingUp class="size-3" />
						{:else if insight.trend === 'down'}
							<TrendingDown class="size-3" />
						{:else}
							<Minus class="size-3" />
						{/if}
						{insight.trendValue}
					</span>
				{/if}
			</div>
		{/if}
	</div>
</button>
