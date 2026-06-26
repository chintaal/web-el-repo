<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import { activeTimer } from '$lib/timetunes/stores/activeTimer.svelte.js';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Switch } from '$lib/components/ui/switch/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { cn } from '$lib/utils.js';
	import Play from '@lucide/svelte/icons/play';
	import Pause from '@lucide/svelte/icons/pause';
	import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
	import SkipForward from '@lucide/svelte/icons/skip-forward';

	const WORK = 'work';
	const SHORT_BREAK = 'short-break';
	const LONG_BREAK = 'long-break';
	type TimerState = typeof WORK | typeof SHORT_BREAK | typeof LONG_BREAK;

	// Settings — timer preferences only, not domain data, so localStorage is fine here.
	let workMinutes = $state(25);
	let shortBreakMinutes = $state(5);
	let longBreakMinutes = $state(15);
	let longBreakInterval = $state(4);
	let notificationsEnabled = $state(true);

	let timerState = $state<TimerState>(WORK);
	let timeLeft = $state(workMinutes * 60);
	let isRunning = $state(false);
	let completedSessions = $state(0);
	let startTime = $state<Date | null>(null);
	let progress = $state(100);
	let sessions = $state<{ type: TimerState; durationMinutes: number }[]>([]);
	let timerInterval: ReturnType<typeof setInterval> | null = null;

	function durationFor(state: TimerState): number {
		if (state === WORK) return workMinutes * 60;
		if (state === SHORT_BREAK) return shortBreakMinutes * 60;
		return longBreakMinutes * 60;
	}

	function formatTime(seconds: number): string {
		const mins = Math.floor(seconds / 60);
		const secs = seconds % 60;
		return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
	}

	function syncMiniTimer() {
		const label =
			timerState === WORK ? 'Focus' : timerState === SHORT_BREAK ? 'Short break' : 'Long break';
		const color =
			timerState === WORK ? '#d97706' : timerState === SHORT_BREAK ? '#10b981' : '#2563eb';
		activeTimer.update({
			mode: 'pomodoro',
			label,
			timeDisplay: formatTime(timeLeft),
			running: isRunning,
			accentColor: color,
			description: 'Pomodoro session'
		});
	}

	function showNotification(title: string, body: string) {
		if (!notificationsEnabled || typeof Notification === 'undefined') return;
		if (Notification.permission === 'granted') new Notification(title, { body });
	}

	onMount(() => {
		if (typeof Notification !== 'undefined' && Notification.permission !== 'granted') {
			Notification.requestPermission();
		}
		const saved = localStorage.getItem('timetunes:pomodoroSettings');
		if (saved) {
			try {
				const s = JSON.parse(saved);
				workMinutes = s.workMinutes ?? workMinutes;
				shortBreakMinutes = s.shortBreakMinutes ?? shortBreakMinutes;
				longBreakMinutes = s.longBreakMinutes ?? longBreakMinutes;
				longBreakInterval = s.longBreakInterval ?? longBreakInterval;
				timeLeft = durationFor(timerState);
			} catch {
				/* ignore malformed settings */
			}
		}
		return () => {
			if (timerInterval) clearInterval(timerInterval);
		};
	});

	onDestroy(() => {
		if (timerInterval) clearInterval(timerInterval);
		localStorage.setItem(
			'timetunes:pomodoroSettings',
			JSON.stringify({ workMinutes, shortBreakMinutes, longBreakMinutes, longBreakInterval })
		);
	});

	function startTimer() {
		if (isRunning) return;
		isRunning = true;
		startTime = new Date();
		timerInterval = setInterval(() => {
			if (timeLeft > 0) {
				timeLeft--;
				progress = (timeLeft / durationFor(timerState)) * 100;
				syncMiniTimer();
			} else {
				completeSession();
			}
		}, 1000);
		syncMiniTimer();
	}

	function pauseTimer() {
		isRunning = false;
		if (timerInterval) clearInterval(timerInterval);
		syncMiniTimer();
	}

	function resetTimer() {
		if (timerInterval) clearInterval(timerInterval);
		isRunning = false;
		startTime = null;
		timeLeft = durationFor(timerState);
		progress = 100;
		activeTimer.clear();
	}

	function skipSession() {
		if (timerInterval) clearInterval(timerInterval);
		completeSession();
	}

	async function completeSession() {
		if (timerInterval) clearInterval(timerInterval);
		isRunning = false;

		const sessionDurationMinutes = durationFor(timerState) / 60;
		sessions = [{ type: timerState, durationMinutes: sessionDurationMinutes }, ...sessions];

		if (timerState === WORK) {
			// Persist completed focus sessions as real TimeTunes entries.
			if (startTime) {
				try {
					await apiClient.createTimeEntry({
						description: 'Pomodoro focus session',
						start_time: startTime.toISOString(),
						end_time: new Date().toISOString(),
						duration: sessionDurationMinutes,
						is_running: false
					});
				} catch (err) {
					toast.error(err instanceof Error ? err.message : 'Failed to save pomodoro session');
				}
			}
			completedSessions++;
			showNotification('Work session complete', 'Take a break!');
			timerState = completedSessions % longBreakInterval === 0 ? LONG_BREAK : SHORT_BREAK;
		} else {
			showNotification('Break is over', 'Time to focus!');
			timerState = WORK;
		}

		startTime = null;
		timeLeft = durationFor(timerState);
		progress = 100;
		syncMiniTimer();
	}

	function switchTo(state: TimerState) {
		timerState = state;
		resetTimer();
	}

	let stateColor = $derived(
		timerState === WORK ? '#d97706' : timerState === SHORT_BREAK ? '#10b981' : '#2563eb'
	);
	let stateLabel = $derived(
		timerState === WORK ? 'Focus' : timerState === SHORT_BREAK ? 'Short break' : 'Long break'
	);
</script>

<div class="mx-auto max-w-5xl px-6 py-8 pb-20">
	<p class="mb-6 text-sm text-muted-foreground">Focus sessions are saved to your TimeTunes entries</p>

	<div class="grid grid-cols-1 gap-6 lg:grid-cols-3">
		<div class="lg:col-span-2 flex flex-col gap-6">
			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<div class="flex flex-col items-center">
					<div class="relative h-56 w-56">
						<svg class="h-full w-full" viewBox="0 0 100 100">
							<circle cx="50" cy="50" r="45" fill="none" stroke="var(--border)" stroke-width="8" />
							<circle
								cx="50" cy="50" r="45" fill="none"
								stroke={stateColor} stroke-width="8" stroke-dasharray="283"
								stroke-dashoffset={283 - (283 * progress) / 100}
								transform="rotate(-90 50 50)"
								style="transition: stroke-dashoffset 0.5s ease-in-out"
							/>
						</svg>
						<div class="absolute inset-0 flex flex-col items-center justify-center">
							<span class="font-mono text-4xl font-bold tabular-nums text-foreground">{formatTime(timeLeft)}</span>
							<span class="text-xs font-medium uppercase tracking-wider text-muted-foreground">{stateLabel}</span>
						</div>
					</div>

					<div class="mt-4 flex items-center gap-1.5">
						{#each Array(longBreakInterval) as _, i (i)}
							<div
								class={cn('h-2 w-2 rounded-full', i < completedSessions % longBreakInterval ? 'bg-primary' : 'bg-muted')}
							></div>
						{/each}
					</div>

					<div class="mt-6 flex gap-2">
						{#if !isRunning}
							<Button onclick={startTimer}><Play class="h-4 w-4" />Start</Button>
						{:else}
							<Button onclick={pauseTimer}><Pause class="h-4 w-4" />Pause</Button>
						{/if}
						<Button variant="outline" onclick={resetTimer}><RotateCcw class="h-4 w-4" />Reset</Button>
						<Button variant="outline" onclick={skipSession}><SkipForward class="h-4 w-4" />Skip</Button>
					</div>

					<div class="mt-4 flex gap-2">
						<Button variant={timerState === WORK ? 'default' : 'secondary'} size="sm" onclick={() => switchTo(WORK)}>Focus</Button>
						<Button variant={timerState === SHORT_BREAK ? 'default' : 'secondary'} size="sm" onclick={() => switchTo(SHORT_BREAK)}>Short break</Button>
						<Button variant={timerState === LONG_BREAK ? 'default' : 'secondary'} size="sm" onclick={() => switchTo(LONG_BREAK)}>Long break</Button>
					</div>
				</div>
			</section>

			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<h2 class="mb-4 text-sm font-semibold text-foreground">Today's sessions</h2>
				{#if sessions.length === 0}
					<p class="py-6 text-center text-sm text-muted-foreground">No completed sessions yet — start your first focus session above.</p>
				{:else}
					<div class="space-y-2">
						{#each sessions.slice(0, 8) as session, i (i)}
							<div class="flex items-center justify-between rounded-lg border border-border/60 px-3 py-2">
								<div class="flex items-center gap-2">
									<span class={cn('h-2 w-2 rounded-full', session.type === WORK ? 'bg-amber-600' : session.type === SHORT_BREAK ? 'bg-emerald-500' : 'bg-blue-600')}></span>
									<span class="text-sm font-medium text-foreground">
										{session.type === WORK ? 'Focus session' : session.type === SHORT_BREAK ? 'Short break' : 'Long break'}
									</span>
								</div>
								<span class="text-xs text-muted-foreground">{session.durationMinutes} min</span>
							</div>
						{/each}
					</div>
				{/if}
			</section>
		</div>

		<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
			<h2 class="mb-4 text-sm font-semibold text-foreground">Settings</h2>
			<div class="space-y-4">
				<div class="space-y-1.5">
					<Label class="text-sm font-medium">Focus duration (min)</Label>
					<Input type="number" min="1" max="60" bind:value={workMinutes} onchange={resetTimer} class="h-9" />
				</div>
				<div class="space-y-1.5">
					<Label class="text-sm font-medium">Short break (min)</Label>
					<Input type="number" min="1" max="30" bind:value={shortBreakMinutes} onchange={resetTimer} class="h-9" />
				</div>
				<div class="space-y-1.5">
					<Label class="text-sm font-medium">Long break (min)</Label>
					<Input type="number" min="1" max="60" bind:value={longBreakMinutes} onchange={resetTimer} class="h-9" />
				</div>
				<div class="space-y-1.5">
					<Label class="text-sm font-medium">Long break interval</Label>
					<Input type="number" min="1" max="10" bind:value={longBreakInterval} class="h-9" />
					<p class="text-xs text-muted-foreground">Focus sessions before a long break</p>
				</div>
				<div class="flex items-center justify-between pt-1">
					<Label class="text-sm font-medium">Sound & notifications</Label>
					<Switch bind:checked={notificationsEnabled} />
				</div>

				<div class="border-t border-border pt-4">
					<h3 class="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Stats</h3>
					<div class="grid grid-cols-2 gap-3">
						<div class="rounded-lg bg-muted/40 p-3">
							<div class="text-xs text-muted-foreground">Focus</div>
							<div class="text-xl font-bold text-foreground">{sessions.filter((s) => s.type === WORK).length}</div>
						</div>
						<div class="rounded-lg bg-muted/40 p-3">
							<div class="text-xs text-muted-foreground">Breaks</div>
							<div class="text-xl font-bold text-foreground">{sessions.filter((s) => s.type !== WORK).length}</div>
						</div>
					</div>
				</div>
			</div>
		</section>
	</div>
</div>
