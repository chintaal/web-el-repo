<script lang="ts">
	import { onMount } from 'svelte';
	import { navigating } from '$app/stores';
	import { apiClient } from '$lib/api/client';
	import type { TtProject, TtTag, TtTimeEntry } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { trackerTimer } from '$lib/timetunes/stores/trackerTimer.svelte.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import Play from '@lucide/svelte/icons/play';
	import Square from '@lucide/svelte/icons/square';
	import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Timer from '@lucide/svelte/icons/timer';

	let { data } = $props();

	let pending = $derived(
		$navigating !== null && $navigating.to?.url.pathname === '/timetunes'
	);

	let projects = $state<TtProject[]>([]);
	let tags = $state<TtTag[]>([]);
	let timeEntries = $state<TtTimeEntry[]>([]);
	let saving = $state(false);

	$effect(() => {
		projects = data.projects;
		tags = data.tags;
		timeEntries = data.timeEntries;
	});

	const timer = trackerTimer;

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

	onMount(() => {
		if (timer.running) timer.syncMiniTimer();
		return () => timer.destroy();
	});

	function startTimer() {
		timer.start();
	}

	async function stopTimer() {
		const snapshot = timer.stop();
		if (!snapshot.startTime) return;

		const endTime = new Date();
		const durationMinutes = snapshot.elapsedMs / 60000;

		saving = true;
		try {
			const entry = await apiClient.createTimeEntry({
				description: timer.description || undefined,
				start_time: snapshot.startTime.toISOString(),
				end_time: endTime.toISOString(),
				duration: durationMinutes,
				is_running: false,
				project_id: timer.selectedProjectId ?? undefined,
				tag_ids: timer.selectedTagIds
			});
			timeEntries = [entry, ...timeEntries];
			toast.success('Time entry saved');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to save time entry');
		} finally {
			saving = false;
			timer.reset();
		}
	}

	function resetTimer() {
		timer.reset();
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

<div class="mx-auto max-w-5xl px-6 py-8 pb-20">
	{#if pending}
		<div aria-busy="true" aria-label="Loading tracker">
			<Skeleton class="mb-8 h-48 w-full rounded-xl" />
			<div class="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2">
				<Skeleton class="h-24 rounded-xl" />
				<Skeleton class="h-24 rounded-xl" />
			</div>
			<Skeleton class="mb-4 h-4 w-40" />
			<Skeleton class="h-64 w-full rounded-xl" />
		</div>
	{:else}
	<section class="mb-8 rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
		<div class="grid grid-cols-1 gap-6 lg:grid-cols-3">
			<div class="flex flex-col items-center justify-center rounded-lg border border-border/60 bg-muted/30 p-6">
				<Timer class="mb-2 h-5 w-5 text-primary" />
				<p class="font-mono text-3xl font-bold tabular-nums text-foreground">
					{formatElapsed(timer.elapsedMs)}
				</p>
				<div class="mt-5 flex gap-2">
					{#if !timer.running}
						<Button onclick={startTimer}><Play class="h-4 w-4" />Start</Button>
					{:else}
						<Button variant="destructive" onclick={stopTimer} disabled={saving}>
							{#if saving}<Spinner class="h-4 w-4" />{:else}<Square class="h-4 w-4" />{/if}Stop
						</Button>
					{/if}
					<Button variant="outline" onclick={resetTimer} disabled={!timer.startTime && !timer.running}>
						<RotateCcw class="h-4 w-4" />Reset
					</Button>
				</div>
			</div>

			<div class="col-span-2 flex flex-col gap-3">
				<Input bind:value={timer.description} placeholder="What are you working on?" class="h-10" />
				<div class="flex flex-col gap-3 sm:flex-row">
					<select
						bind:value={timer.selectedProjectId}
						class="h-10 flex-1 rounded-lg border border-border bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
					>
						<option value={null}>No project</option>
						{#each projects as project (project.id)}
							<option value={project.id}>{project.name}</option>
						{/each}
					</select>
					<select
						multiple
						bind:value={timer.selectedTagIds}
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
