<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { apiClient } from '$lib/api/client';
	import type { TtProject, TtTag, TtTimeEntry } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import Play from '@lucide/svelte/icons/play';
	import Square from '@lucide/svelte/icons/square';
	import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Timer from '@lucide/svelte/icons/timer';
	import FolderKanban from '@lucide/svelte/icons/folder-kanban';
	import Tags from '@lucide/svelte/icons/tags';
	import BarChart3 from '@lucide/svelte/icons/bar-chart-3';

	let loading = $state(true);
	let projects = $state<TtProject[]>([]);
	let tags = $state<TtTag[]>([]);
	let timeEntries = $state<TtTimeEntry[]>([]);

	// Timer state — only persisted to the backend once stopped.
	let timerRunning = $state(false);
	let startTime = $state<Date | null>(null);
	let elapsedMs = $state(0);
	let description = $state('');
	let selectedProjectId = $state<string | null>(null);
	let selectedTagIds = $state<string[]>([]);
	let saving = $state(false);
	let timerInterval: ReturnType<typeof setInterval> | null = null;

	function formatDuration(minutes: number | undefined | null): string {
		const totalSeconds = Math.round((minutes ?? 0) * 60);
		const h = Math.floor(totalSeconds / 3600);
		const m = Math.floor((totalSeconds % 3600) / 60);
		const s = totalSeconds % 60;
		return [h, m, s].map((v) => v.toString().padStart(2, '0')).join(':');
	}

	function formatElapsed(ms: number): string {
		const totalSeconds = Math.floor(ms / 1000);
		const h = Math.floor(totalSeconds / 3600);
		const m = Math.floor((totalSeconds % 3600) / 60);
		const s = totalSeconds % 60;
		return [h, m, s].map((v) => v.toString().padStart(2, '0')).join(':');
	}

	function formatDate(date: Date): string {
		return date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
	}

	async function loadAll() {
		loading = true;
		try {
			const [p, t, e] = await Promise.all([
				apiClient.listTtProjects(),
				apiClient.listTtTags(),
				apiClient.listTimeEntries({ limit: 50 })
			]);
			projects = p;
			tags = t;
			timeEntries = e;
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to load TimeTunes data');
		} finally {
			loading = false;
		}
	}

	onMount(() => {
		loadAll();
		return () => {
			if (timerInterval) clearInterval(timerInterval);
		};
	});

	function startTimer() {
		if (timerRunning) return;
		startTime = new Date();
		timerRunning = true;
		timerInterval = setInterval(() => {
			elapsedMs = startTime ? Date.now() - startTime.getTime() : 0;
		}, 1000);
	}

	async function stopTimer() {
		if (!timerRunning || !startTime) return;
		timerRunning = false;
		if (timerInterval) clearInterval(timerInterval);

		const endTime = new Date();
		const durationMinutes = (endTime.getTime() - startTime.getTime()) / 60000;

		saving = true;
		try {
			const entry = await apiClient.createTimeEntry({
				description: description || undefined,
				start_time: startTime.toISOString(),
				end_time: endTime.toISOString(),
				duration: durationMinutes,
				is_running: false,
				project_id: selectedProjectId ?? undefined,
				tag_ids: selectedTagIds
			});
			timeEntries = [entry, ...timeEntries];
			toast.success('Time entry saved');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to save time entry');
		} finally {
			saving = false;
			resetTimer();
		}
	}

	function resetTimer() {
		startTime = null;
		elapsedMs = 0;
		description = '';
		selectedProjectId = null;
		selectedTagIds = [];
		if (timerInterval) clearInterval(timerInterval);
		timerRunning = false;
	}

	async function deleteEntry(entryId: string) {
		try {
			await apiClient.deleteTimeEntry(entryId);
			timeEntries = timeEntries.filter((e) => e.id !== entryId);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to delete time entry');
		}
	}

	function getProjectById(projectId: string | undefined | null) {
		if (!projectId) return null;
		return projects.find((p) => p.id === projectId) ?? null;
	}

	let entriesByDate = $derived.by(() => {
		const groups: Record<string, TtTimeEntry[]> = {};
		for (const entry of timeEntries) {
			const key = new Date(entry.start_time).toLocaleDateString();
			(groups[key] ??= []).push(entry);
		}
		return groups;
	});

	let todayTotalMinutes = $derived.by(() => {
		const todayKey = new Date().toLocaleDateString();
		return (entriesByDate[todayKey] ?? []).reduce((sum, e) => sum + (e.duration ?? 0), 0);
	});

	let weekTotalMinutes = $derived.by(() => {
		const now = new Date();
		const weekStart = new Date(now);
		weekStart.setDate(now.getDate() - now.getDay());
		weekStart.setHours(0, 0, 0, 0);
		return timeEntries
			.filter((e) => new Date(e.start_time) >= weekStart)
			.reduce((sum, e) => sum + (e.duration ?? 0), 0);
	});
</script>

<div data-accent="amber" class="mx-auto max-w-5xl px-6 py-10 pb-20">
	<!-- Page header -->
	<header class="mb-8 flex items-start justify-between gap-4">
		<div>
			<h1 class="font-display text-[1.875rem] font-bold leading-tight tracking-tight text-foreground">
				TimeTunes
			</h1>
			<p class="mt-1 text-sm text-muted-foreground">Track time across projects and topics</p>
		</div>
		<div class="flex items-center gap-2">
			<Button variant="outline" size="sm" onclick={() => goto('/timetunes/projects')}>
				<FolderKanban class="h-4 w-4" />Projects
			</Button>
			<Button variant="outline" size="sm" onclick={() => goto('/timetunes/tags')}>
				<Tags class="h-4 w-4" />Tags
			</Button>
			<Button variant="outline" size="sm" onclick={() => goto('/timetunes/reports')}>
				<BarChart3 class="h-4 w-4" />Reports
			</Button>
		</div>
	</header>

	{#if loading}
		<div class="flex items-center justify-center py-20 text-muted-foreground">
			<Spinner class="h-5 w-5" />
		</div>
	{:else}
		<!-- Timer -->
		<section class="mb-8 rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
			<div class="grid grid-cols-1 gap-6 lg:grid-cols-3">
				<div class="flex flex-col items-center justify-center rounded-lg border border-border/60 bg-muted/30 p-6">
					<Timer class="mb-2 h-5 w-5 text-primary" />
					<p class="font-mono text-3xl font-bold tabular-nums text-foreground">{formatElapsed(elapsedMs)}</p>
					<div class="mt-5 flex gap-2">
						{#if !timerRunning}
							<Button onclick={startTimer}><Play class="h-4 w-4" />Start</Button>
						{:else}
							<Button variant="destructive" onclick={stopTimer} disabled={saving}>
								{#if saving}<Spinner class="h-4 w-4" />{:else}<Square class="h-4 w-4" />{/if}Stop
							</Button>
						{/if}
						<Button variant="outline" onclick={resetTimer} disabled={!startTime && !timerRunning}>
							<RotateCcw class="h-4 w-4" />Reset
						</Button>
					</div>
				</div>

				<div class="col-span-2 flex flex-col gap-3">
					<Input bind:value={description} placeholder="What are you working on?" class="h-10" />
					<div class="flex flex-col gap-3 sm:flex-row">
						<select
							bind:value={selectedProjectId}
							class="h-10 flex-1 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
						>
							<option value={null}>No project</option>
							{#each projects as project (project.id)}
								<option value={project.id}>{project.name}</option>
							{/each}
						</select>
						<select
							multiple
							bind:value={selectedTagIds}
							class="h-10 flex-1 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
						>
							{#each tags as tag (tag.id)}
								<option value={tag.id}>{tag.name}</option>
							{/each}
						</select>
					</div>
				</div>
			</div>
		</section>

		<!-- Summary -->
		<section class="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2">
			<div class="rounded-xl border border-border bg-card p-5 shadow-[var(--shadow-xs)]">
				<h3 class="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Today</h3>
				<p class="mt-1 font-mono text-2xl font-bold text-foreground">{formatDuration(todayTotalMinutes)}</p>
			</div>
			<div class="rounded-xl border border-border bg-card p-5 shadow-[var(--shadow-xs)]">
				<h3 class="text-xs font-semibold uppercase tracking-wide text-muted-foreground">This week</h3>
				<p class="mt-1 font-mono text-2xl font-bold text-foreground">{formatDuration(weekTotalMinutes)}</p>
			</div>
		</section>

		<!-- Entries -->
		<section>
			<h2 class="mb-4 font-display text-sm font-semibold text-foreground">Recent time entries</h2>

			{#each Object.entries(entriesByDate) as [dateKey, entries] (dateKey)}
				<div class="mb-6">
					<h3 class="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
						{formatDate(new Date(dateKey))}
					</h3>
					<div class="overflow-hidden rounded-xl border border-border bg-card shadow-[var(--shadow-xs)]">
						{#each entries as entry, i (entry.id)}
							{@const project = getProjectById(entry.project_id)}
							<div class={['flex items-center justify-between gap-3 px-4 py-3', i > 0 && 'border-t border-border/60']}>
								<div class="min-w-0 flex-1">
									<div class="flex items-center gap-1.5 text-xs text-muted-foreground">
										{#if project}
											<span class="h-2 w-2 rounded-full" style="background: {project.color}"></span>
											<span>{project.name}</span>
										{:else}
											<span>No project</span>
										{/if}
									</div>
									<p class="truncate text-sm font-medium text-foreground">{entry.description || 'Untitled'}</p>
									{#if entry.tags?.length}
										<div class="mt-1.5 flex flex-wrap gap-1.5">
											{#each entry.tags as tag (tag.id)}
												<span class="rounded-md bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">{tag.name}</span>
											{/each}
										</div>
									{/if}
								</div>
								<div class="flex shrink-0 items-center gap-3">
									<span class="font-mono text-sm font-semibold tabular-nums text-foreground">
										{formatDuration(entry.duration)}
									</span>
									<button
										class="flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
										onclick={() => deleteEntry(entry.id)}
										title="Delete entry"
									>
										<Trash2 class="h-3.5 w-3.5" />
									</button>
								</div>
							</div>
						{/each}
					</div>
				</div>
			{/each}

			{#if Object.keys(entriesByDate).length === 0}
				<div class="flex flex-col items-center py-16 text-center text-muted-foreground">
					<Timer class="mb-3 h-8 w-8 opacity-40" />
					<p class="text-sm">No time entries yet. Start the timer above to track your first session.</p>
				</div>
			{/if}
		</section>
	{/if}
</div>
