<script lang="ts">
	import { onMount } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import type { TtProject, TtProjectTimeSummary, TtDailyTimeSummary } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import { cn } from '$lib/utils.js';

	let loading = $state(true);
	let projects = $state<TtProject[]>([]);
	let selectedProjectIds = $state<string[]>([]);
	let selectedDateRange = $state<'today' | 'yesterday' | 'week' | 'month'>('week');

	let totalMinutes = $state(0);
	let byProject = $state<TtProjectTimeSummary[]>([]);
	let byDay = $state<TtDailyTimeSummary[]>([]);

	let barChartCanvas = $state<HTMLCanvasElement>();
	let pieChartCanvas = $state<HTMLCanvasElement>();
	let barChart: any;
	let pieChart: any;
	let ChartJs: any;

	function dateRangeBounds(range: typeof selectedDateRange): { start: Date; end: Date } {
		const now = new Date();
		if (range === 'today') {
			const start = new Date(now);
			start.setHours(0, 0, 0, 0);
			const end = new Date(now);
			end.setHours(23, 59, 59, 999);
			return { start, end };
		}
		if (range === 'yesterday') {
			const start = new Date(now);
			start.setDate(now.getDate() - 1);
			start.setHours(0, 0, 0, 0);
			const end = new Date(start);
			end.setHours(23, 59, 59, 999);
			return { start, end };
		}
		if (range === 'month') {
			const start = new Date(now.getFullYear(), now.getMonth(), 1);
			const end = new Date(now.getFullYear(), now.getMonth() + 1, 0, 23, 59, 59, 999);
			return { start, end };
		}
		// week — Sunday through Saturday
		const start = new Date(now);
		start.setDate(now.getDate() - now.getDay());
		start.setHours(0, 0, 0, 0);
		const end = new Date(start);
		end.setDate(start.getDate() + 6);
		end.setHours(23, 59, 59, 999);
		return { start, end };
	}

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
		loading = true;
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
			loading = false;
		}
	}

	onMount(() => {
		(async () => {
			try {
				projects = await apiClient.listTtProjects();
				selectedProjectIds = projects.map((p) => p.id);
			} catch (err) {
				toast.error(err instanceof Error ? err.message : 'Failed to load projects');
			}
			const chartModule = await import('chart.js/auto');
			ChartJs = chartModule.default;
			await loadReport();
		})();

		return () => {
			barChart?.destroy();
			pieChart?.destroy();
		};
	});

	$effect(() => {
		void selectedDateRange;
		loadReport();
	});

	function colorFor(projectId: string): string {
		return projects.find((p) => p.id === projectId)?.color ?? '#9ca3af';
	}

	$effect(() => {
		if (!ChartJs || loading) return;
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
			const data = filteredByProject.filter((p) => p.total_duration_minutes > 0);
			pieChart = new ChartJs(pieChartCanvas, {
				type: 'doughnut',
				data: {
					labels: data.map((p) => p.project_name),
					datasets: [
						{
							data: data.map((p) => p.total_duration_minutes / 60),
							backgroundColor: data.map((p) => colorFor(p.project_id)),
							borderWidth: 1
						}
					]
				},
				options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } } }
			});
		}
	});

	function toggleProject(projectId: string) {
		if (selectedProjectIds.includes(projectId)) {
			if (selectedProjectIds.length > 1) selectedProjectIds = selectedProjectIds.filter((id) => id !== projectId);
		} else {
			selectedProjectIds = [...selectedProjectIds, projectId];
		}
	}
</script>

<div data-accent="amber" class="mx-auto max-w-5xl px-6 py-10 pb-20">
	<header class="mb-6 flex flex-wrap items-start justify-between gap-4">
		<div>
			<h1 class="font-display text-[1.875rem] font-bold leading-tight tracking-tight text-foreground">Reports</h1>
			<p class="mt-1 text-sm text-muted-foreground">{formatDate(startDate)} – {formatDate(endDate)} · {formatMinutes(totalMinutes)} tracked</p>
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

	{#if loading}
		<div class="flex items-center justify-center py-20 text-muted-foreground"><Spinner class="h-5 w-5" /></div>
	{:else}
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
