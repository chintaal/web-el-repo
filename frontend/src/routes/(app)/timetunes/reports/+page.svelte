<script lang="ts">
	import { onMount } from 'svelte';
	import { navigating } from '$app/stores';
	import { apiClient } from '$lib/api/client';
	import type { TtProject, TtProjectTimeSummary, TtDailyTimeSummary } from '$lib/api/client';
	import { dateRangeBounds, type TtDateRange } from '$lib/timetunes/dateRange';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import ActivityHeatmap from '$lib/timetunes/components/ActivityHeatmap.svelte';
	import TrackingStreak from '$lib/timetunes/components/TrackingStreak.svelte';

	let { data } = $props();

	let pending = $derived(
		$navigating !== null && $navigating.to?.url.pathname === '/timetunes/reports'
	);

	let projects = $state<TtProject[]>([]);
	let selectedProjectIds = $state<string[]>([]);
	let selectedDateRange = $state<TtDateRange>('week');
	let reportLoading = $state(false);

	let totalMinutes = $state(0);
	let byProject = $state<TtProjectTimeSummary[]>([]);
	let byDay = $state<TtDailyTimeSummary[]>([]);

	let barChartCanvas = $state<HTMLCanvasElement>();
	let pieChartCanvas = $state<HTMLCanvasElement>();
	let barChart: any;
	let pieChart: any;
	let ChartJs: any;

	$effect(() => {
		projects = data.projects;
		selectedProjectIds = data.projects.map((p) => p.id);
		totalMinutes = data.totalMinutes;
		byProject = data.byProject;
		byDay = data.byDay;
	});

	function formatMinutes(minutes: number): string {
		const h = Math.floor(minutes / 60);
		const m = Math.round(minutes % 60);
		return `${h}h ${m}m`;
	}

	function formatDate(date: Date): string {
		return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
	}

	let { start: startDate, end: endDate } = $derived(dateRangeBounds(selectedDateRange));

	let filteredByProject = $derived(byProject.filter((p) => selectedProjectIds.includes(p.project_id)));

	async function loadReport() {
		reportLoading = true;
		try {
			const startIso = startDate.toISOString();
			const endIso = endDate.toISOString();
			const [summary, projectBreakdown, dayBreakdown] = await Promise.all([
				apiClient.getTtTimeSummary({ startDate: startIso, endDate: endIso }),
				apiClient.getTtTimeByProject({ startDate: startIso, endDate: endIso }),
				apiClient.getTtTimeByDay({ startDate: startIso, endDate: endIso })
			]);
			totalMinutes = summary.total_duration_minutes;
			byProject = projectBreakdown;
			byDay = dayBreakdown;
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to load report');
		} finally {
			reportLoading = false;
		}
	}

	onMount(() => {
		let destroyed = false;
		import('chart.js/auto').then((chartModule) => {
			if (!destroyed) ChartJs = chartModule.default;
		});

		return () => {
			destroyed = true;
			barChart?.destroy();
			pieChart?.destroy();
		};
	});

	let skipInitialReportFetch = true;

	$effect(() => {
		void selectedDateRange;
		void startDate.getTime();
		if (skipInitialReportFetch) {
			skipInitialReportFetch = false;
			return;
		}
		loadReport();
	});

	function colorFor(projectId: string): string {
		return projects.find((p) => p.id === projectId)?.color ?? '#9ca3af';
	}

	$effect(() => {
		if (!ChartJs || reportLoading) return;
		barChart?.destroy();
		pieChart?.destroy();

		if (barChartCanvas) {
			const dayLabels = byDay.map((d) => formatDate(new Date(d.date)));
			const datasets = projects
				.filter((p) => selectedProjectIds.includes(p.id))
				.map((p) => ({
					label: p.name,
					data: byDay.map((d) => (d.projects?.[p.id] ?? 0) / 60),
					backgroundColor: p.color,
					borderColor: p.color,
					borderWidth: 1
				}));
			barChart = new ChartJs(barChartCanvas, {
				type: 'bar',
				data: { labels: dayLabels, datasets },
				options: {
					responsive: true,
					maintainAspectRatio: false,
					plugins: { legend: { position: 'bottom' } },
					scales: { x: { stacked: true }, y: { stacked: true, ticks: { callback: (v: number) => `${v}h` } } }
				}
			});
		}

		if (pieChartCanvas) {
			const chartData = filteredByProject.filter((p) => p.total_duration_minutes > 0);
			pieChart = new ChartJs(pieChartCanvas, {
				type: 'doughnut',
				data: {
					labels: chartData.map((p) => p.project_name),
					datasets: [
						{
							data: chartData.map((p) => p.total_duration_minutes / 60),
							backgroundColor: chartData.map((p) => colorFor(p.project_id)),
							borderWidth: 1
						}
					]
				},
				options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } } }
			});
		}
	});

	function computeStreakStats(dayMinutes: Map<string, number>) {
		let currentStreak = 0;
		let longestStreak = 0;
		let run = 0;

		const cursor = new Date();
		cursor.setHours(0, 0, 0, 0);

		for (let i = 0; i < 365; i++) {
			const key = cursor.toLocaleDateString();
			if ((dayMinutes.get(key) ?? 0) > 0) {
				currentStreak++;
			} else if (i > 0) {
				break;
			}
			cursor.setDate(cursor.getDate() - 1);
		}

		const allDates = [...dayMinutes.entries()]
			.filter(([, minutes]) => minutes > 0)
			.map(([key]) => new Date(key))
			.sort((a, b) => a.getTime() - b.getTime());

		for (let i = 0; i < allDates.length; i++) {
			run = 1;
			for (let j = i + 1; j < allDates.length; j++) {
				const diff = (allDates[j].getTime() - allDates[j - 1].getTime()) / 86400000;
				if (diff === 1) run++;
				else break;
			}
			longestStreak = Math.max(longestStreak, run);
		}

		const monthStart = new Date();
		monthStart.setDate(1);
		monthStart.setHours(0, 0, 0, 0);
		let activeDaysThisMonth = 0;
		for (const [key, minutes] of dayMinutes) {
			const d = new Date(key);
			if (d >= monthStart && minutes > 0) activeDaysThisMonth++;
		}

		return { currentStreak, longestStreak, activeDaysThisMonth };
	}

	let heatmapDays = $derived.by(() => {
		const days: { date: Date; minutes: number }[] = [];
		const dayMap = new Map<string, number>();
		for (const d of byDay) {
			dayMap.set(new Date(d.date).toLocaleDateString(), d.total_duration_minutes ?? 0);
		}
		for (let i = 27; i >= 0; i--) {
			const date = new Date();
			date.setDate(date.getDate() - i);
			date.setHours(0, 0, 0, 0);
			const key = date.toLocaleDateString();
			days.push({ date, minutes: dayMap.get(key) ?? 0 });
		}
		return days;
	});

	let streakStats = $derived.by(() => {
		const dayMap = new Map<string, number>();
		for (const d of byDay) {
			dayMap.set(new Date(d.date).toLocaleDateString(), d.total_duration_minutes ?? 0);
		}
		return computeStreakStats(dayMap);
	});

	function toggleProject(projectId: string) {
		if (selectedProjectIds.includes(projectId)) {
			if (selectedProjectIds.length > 1) selectedProjectIds = selectedProjectIds.filter((id) => id !== projectId);
		} else {
			selectedProjectIds = [...selectedProjectIds, projectId];
		}
	}
</script>

<div class="mx-auto max-w-5xl px-6 py-8 pb-20">
	<header class="mb-6 flex flex-wrap items-start justify-between gap-4">
		<div>
			<p class="text-sm text-muted-foreground">
				{formatDate(startDate)} – {formatDate(endDate)} · {formatMinutes(totalMinutes)} tracked
			</p>
		</div>
		<select
			bind:value={selectedDateRange}
			class="h-9 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
		>
			<option value="today">Today</option>
			<option value="yesterday">Yesterday</option>
			<option value="week">This week</option>
			<option value="month">This month</option>
		</select>
	</header>

	<div class="mb-8 flex flex-wrap gap-2">
		{#each projects as project (project.id)}
			<Button
				variant={selectedProjectIds.includes(project.id) ? 'default' : 'secondary'}
				size="sm"
				onclick={() => toggleProject(project.id)}
			>
				<span class="h-2 w-2 rounded-full" style="background: {project.color}"></span>
				{project.name}
			</Button>
		{/each}
	</div>

	{#if pending || reportLoading}
		<section class="mb-8 space-y-4" aria-busy="true" aria-label="Loading report data">
			<Skeleton class="h-28 w-full rounded-xl" />
			<Skeleton class="h-48 w-full rounded-xl" />
		</section>
		<div class="mb-8 grid grid-cols-1 gap-6 lg:grid-cols-2">
			<Skeleton class="h-80 rounded-xl" />
			<Skeleton class="h-80 rounded-xl" />
		</div>
		<Skeleton class="h-48 w-full rounded-xl" />
	{:else}
		<section class="mb-8 space-y-4">
			<TrackingStreak
				currentStreak={streakStats.currentStreak}
				longestStreak={streakStats.longestStreak}
				activeDaysThisMonth={streakStats.activeDaysThisMonth}
			/>
			<div class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<h2 class="mb-1 text-sm font-semibold text-foreground">Activity heatmap</h2>
				<p class="mb-4 text-xs text-muted-foreground">Last 28 days of tracked time</p>
				<ActivityHeatmap days={heatmapDays} />
			</div>
		</section>

		<div class="mb-8 grid grid-cols-1 gap-6 lg:grid-cols-2">
			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<h2 class="mb-4 text-sm font-semibold text-foreground">Time per day</h2>
				<div class="h-64"><canvas bind:this={barChartCanvas}></canvas></div>
			</section>
			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<h2 class="mb-4 text-sm font-semibold text-foreground">Project distribution</h2>
				<div class="h-64"><canvas bind:this={pieChartCanvas}></canvas></div>
			</section>
		</div>

		<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
			<h2 class="mb-4 text-sm font-semibold text-foreground">By project</h2>
			{#if filteredByProject.length === 0}
				<p class="py-6 text-center text-sm text-muted-foreground">No tracked time in this range.</p>
			{:else}
				<div class="overflow-hidden rounded-lg border border-border/60">
					<table class="min-w-full">
						<thead>
							<tr class="border-b border-border/60 text-left text-xs font-medium text-muted-foreground">
								<th class="px-4 py-2.5">Project</th>
								<th class="px-4 py-2.5">Time</th>
								<th class="px-4 py-2.5">% of total</th>
							</tr>
						</thead>
						<tbody>
							{#each filteredByProject as p (p.project_id)}
								<tr class="border-b border-border/40 last:border-0">
									<td class="flex items-center gap-2 px-4 py-3">
										<span class="h-2.5 w-2.5 rounded-full" style="background: {colorFor(p.project_id)}"></span>
										<span class="text-sm font-medium text-foreground">{p.project_name}</span>
									</td>
									<td class="px-4 py-3 text-sm text-foreground">{formatMinutes(p.total_duration_minutes)}</td>
									<td class="px-4 py-3 text-sm text-muted-foreground">{p.percentage_of_total.toFixed(1)}%</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		</section>
	{/if}
</div>
