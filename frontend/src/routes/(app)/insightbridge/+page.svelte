<script lang="ts">
	import { goto } from '$app/navigation';
	import InsightCard, { type InsightCardData } from '$lib/insightbridge/components/InsightCard.svelte';
	import { loadInsightFeed, type InsightFeedItem } from '$lib/insightbridge/feed';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import {
		Empty,
		EmptyHeader,
		EmptyMedia,
		EmptyTitle,
		EmptyDescription,
		EmptyContent
	} from '$lib/components/ui/empty/index.js';
	import { Alert, AlertTitle, AlertDescription } from '$lib/components/ui/alert/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import Timer from '@lucide/svelte/icons/timer';
	import Target from '@lucide/svelte/icons/target';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Youtube from '@lucide/svelte/icons/youtube';
	import LineChart from '@lucide/svelte/icons/line-chart';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import AlertCircle from '@lucide/svelte/icons/alert-circle';
	import type { Component } from 'svelte';

	let { data } = $props();

	let refreshedInsights = $state<InsightFeedItem[] | null>(null);
	let refreshError = $state<string | null>(null);
	let refreshing = $state(false);
	let lastUpdated = $state(new Date());

	const insights = $derived(refreshedInsights ?? data.insights);
	const pageError = $derived(data.loadError);

	const iconMap: Record<InsightFeedItem['iconKey'], Component> = {
		'book-open': BookOpen,
		timer: Timer,
		target: Target,
		sparkles: Sparkles,
		youtube: Youtube
	};

	const cardInsights = $derived.by(() => insights.map(toCardData));

	const actionNeededCount = $derived.by(
		() => insights.filter((i) => i.trend === 'down' || i.trend === 'flat').length
	);
	const trendingUpCount = $derived.by(() => insights.filter((i) => i.trend === 'up').length);
	const connectedApps = $derived.by(() => new Set(insights.map((i) => i.app)).size);

	function toCardData(item: InsightFeedItem): InsightCardData {
		return {
			...item,
			icon: iconMap[item.iconKey]
		};
	}

	async function refreshInsights() {
		if (refreshing) return;
		refreshing = true;
		refreshError = null;
		try {
			refreshedInsights = await loadInsightFeed();
			refreshError = null;
			lastUpdated = new Date();
		} catch (err) {
			refreshError = err instanceof Error ? err.message : 'Failed to refresh insights';
		} finally {
			refreshing = false;
		}
	}

	function openInsight(insight: InsightCardData) {
		if (insight.href) goto(insight.href);
	}
</script>

<div class="mx-auto max-w-6xl px-6 py-10 pb-20">
	<header class="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
		<div>
			<div class="mb-2 inline-flex items-center gap-2 rounded-full border border-border/70 bg-muted/40 px-2.5 py-1 text-[11px] font-medium text-muted-foreground">
				<LineChart class="size-3.5" />
				Cross-app insights
			</div>
			<h1 class="font-display text-[1.875rem] font-bold leading-tight tracking-tight">InsightBridge</h1>
			<p class="mt-1 max-w-xl text-sm text-muted-foreground">
				Signals from Library, TimeTunes, HabitForge, and more — one polished grid to spot what needs attention.
			</p>
		</div>
		<div class="flex items-center gap-3">
			<p class="text-xs text-muted-foreground">
				Updated {lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
			</p>
			<Button variant="outline" size="sm" class="gap-1.5" onclick={refreshInsights} disabled={refreshing}>
				<RefreshCw class={refreshing ? 'size-3.5 animate-spin' : 'size-3.5'} />
				Refresh
			</Button>
		</div>
	</header>

	{#if pageError}
		<Alert variant="destructive" class="mb-6">
			<AlertCircle />
			<AlertTitle>Could not load insights</AlertTitle>
			<AlertDescription>{pageError}</AlertDescription>
		</Alert>
	{/if}

	{#if refreshError}
		<Alert variant="destructive" class="mb-6">
			<AlertCircle />
			<AlertTitle>Refresh failed</AlertTitle>
			<AlertDescription>{refreshError}</AlertDescription>
		</Alert>
	{/if}

	<section class="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="Summary" aria-busy={refreshing}>
		{#if refreshing}
			{#each Array(4) as _, i (i)}
				<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
					<Skeleton class="mb-2 h-3 w-20" />
					<Skeleton class="h-8 w-12" />
				</div>
			{/each}
		{:else}
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<p class="text-[11px] text-muted-foreground">Active insights</p>
				<p class="mt-1 font-display text-2xl font-bold tabular-nums">{insights.length}</p>
			</div>
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<p class="text-[11px] text-muted-foreground">Apps connected</p>
				<p class="mt-1 font-display text-2xl font-bold tabular-nums">{connectedApps}</p>
			</div>
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<p class="text-[11px] text-muted-foreground">Action needed</p>
				<p class="mt-1 font-display text-2xl font-bold tabular-nums text-warning-foreground">{actionNeededCount}</p>
			</div>
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<p class="text-[11px] text-muted-foreground">Trending up</p>
				<p class="mt-1 font-display text-2xl font-bold tabular-nums text-success">{trendingUpCount}</p>
			</div>
		{/if}
	</section>

	{#if refreshing}
		<section class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-label="Insight cards" aria-busy="true">
			{#each Array(6) as _, i (i)}
				<div class="rounded-xl border border-border bg-card p-5 shadow-[var(--shadow-xs)]">
					<Skeleton class="mb-3 h-4 w-24" />
					<Skeleton class="mb-2 h-6 w-3/4" />
					<Skeleton class="mb-4 h-12 w-full" />
					<Skeleton class="h-8 w-20" />
				</div>
			{/each}
		</section>
	{:else if insights.length === 0}
		<Empty class="border border-dashed bg-muted/20 py-12">
			<EmptyHeader>
				<EmptyMedia variant="icon">
					<LineChart class="h-5 w-5" />
				</EmptyMedia>
				<EmptyTitle>No insights yet</EmptyTitle>
				<EmptyDescription>
					Connect your apps and check back — cross-app signals will appear here when there is something to review.
				</EmptyDescription>
			</EmptyHeader>
			<EmptyContent>
				<Button size="sm" variant="outline" onclick={refreshInsights}>Refresh feed</Button>
			</EmptyContent>
		</Empty>
	{:else}
		<section class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-label="Insight cards">
			{#each cardInsights as insight (insight.id)}
				<InsightCard {insight} onclick={() => openInsight(insight)} />
			{/each}
		</section>
	{/if}
</div>
