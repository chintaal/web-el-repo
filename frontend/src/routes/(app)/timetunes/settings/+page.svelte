<script lang="ts">
	import { onMount } from 'svelte';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Switch } from '$lib/components/ui/switch/index.js';
	import * as Tabs from '$lib/components/ui/tabs/index.js';
	import { Separator } from '$lib/components/ui/separator/index.js';

	let settings = $state({
		roundTime: 'nearest_15min',
		trackIdleTime: true,
		autoStartOnAppOpen: false,
		showNotifications: true,
		pomodoroEnabled: true,
		pomodoroWorkDuration: 25,
		pomodoroBreakDuration: 5,
		weekStartsOn: 0
	});

	let profile = $state({
		name: 'Jane Smith',
		email: 'jane.smith@example.com',
		jobTitle: 'Product Designer',
		timeZone: 'America/New_York'
	});

	const timeZones = [
		'America/Los_Angeles',
		'America/Denver',
		'America/Chicago',
		'America/New_York',
		'Europe/London',
		'Europe/Paris',
		'Asia/Tokyo',
		'Australia/Sydney'
	];

	onMount(() => {
		const saved = localStorage.getItem('timetunes:settings');
		if (saved) {
			try {
				settings = { ...settings, ...JSON.parse(saved) };
			} catch {
				/* ignore */
			}
		}
	});

	function saveSettings() {
		localStorage.setItem('timetunes:settings', JSON.stringify(settings));
		toast.success('Settings saved');
	}
</script>

<div class="mx-auto max-w-3xl px-6 py-8 pb-20">
	<div class="mb-6 flex items-center justify-between gap-4">
		<p class="text-sm text-muted-foreground">Preferences for tracking, pomodoro, and profile</p>
		<Button size="sm" onclick={saveSettings}>Save changes</Button>
	</div>

	<Tabs.Root value="preferences" class="space-y-6">
		<Tabs.List class="grid w-full grid-cols-2">
			<Tabs.Trigger value="preferences">Preferences</Tabs.Trigger>
			<Tabs.Trigger value="profile">Profile</Tabs.Trigger>
		</Tabs.List>

		<Tabs.Content value="preferences" class="space-y-6">
			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<h2 class="mb-4 font-display text-sm font-semibold text-foreground">Time tracking</h2>
				<div class="space-y-5">
					<div class="space-y-1.5">
						<Label class="text-sm font-medium">Round time entries</Label>
						<select
							bind:value={settings.roundTime}
							class="h-9 w-full max-w-xs rounded-lg border border-border bg-background px-3 text-sm"
						>
							<option value="none">Don't round</option>
							<option value="nearest_5min">Nearest 5 minutes</option>
							<option value="nearest_15min">Nearest 15 minutes</option>
							<option value="nearest_30min">Nearest 30 minutes</option>
						</select>
					</div>

					<div class="flex items-center justify-between">
						<div>
							<Label class="text-sm font-medium">Track idle time</Label>
							<p class="text-xs text-muted-foreground">Detect gaps during active sessions</p>
						</div>
						<Switch bind:checked={settings.trackIdleTime} />
					</div>

					<div class="flex items-center justify-between">
						<div>
							<Label class="text-sm font-medium">Auto-start on open</Label>
							<p class="text-xs text-muted-foreground">Begin timer when opening TimeTunes</p>
						</div>
						<Switch bind:checked={settings.autoStartOnAppOpen} />
					</div>

					<div class="flex items-center justify-between">
						<div>
							<Label class="text-sm font-medium">Timer notifications</Label>
							<p class="text-xs text-muted-foreground">Browser alerts when sessions end</p>
						</div>
						<Switch bind:checked={settings.showNotifications} />
					</div>

					<div class="space-y-1.5">
						<Label class="text-sm font-medium">Week starts on</Label>
						<select
							bind:value={settings.weekStartsOn}
							class="h-9 w-full max-w-xs rounded-lg border border-border bg-background px-3 text-sm"
						>
							<option value={0}>Sunday</option>
							<option value={1}>Monday</option>
						</select>
					</div>
				</div>
			</section>

			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<div class="mb-4 flex items-center justify-between">
					<h2 class="font-display text-sm font-semibold text-foreground">Pomodoro defaults</h2>
					<Switch bind:checked={settings.pomodoroEnabled} />
				</div>

				{#if settings.pomodoroEnabled}
					<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
						<div class="space-y-1.5">
							<Label class="text-sm font-medium">Work duration (min)</Label>
							<Input type="number" min="1" max="120" bind:value={settings.pomodoroWorkDuration} class="h-9" />
						</div>
						<div class="space-y-1.5">
							<Label class="text-sm font-medium">Break duration (min)</Label>
							<Input type="number" min="1" max="60" bind:value={settings.pomodoroBreakDuration} class="h-9" />
						</div>
					</div>
				{/if}
			</section>

			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<h2 class="mb-4 font-display text-sm font-semibold text-foreground">Data</h2>
				<p class="mb-4 text-sm text-muted-foreground">Export or import your time entries (coming soon).</p>
				<div class="flex flex-wrap gap-2">
					<Button variant="outline" size="sm" disabled>Export CSV</Button>
					<Button variant="outline" size="sm" disabled>Import data</Button>
				</div>
			</section>
		</Tabs.Content>

		<Tabs.Content value="profile" class="space-y-6">
			<section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
				<h2 class="mb-4 font-display text-sm font-semibold text-foreground">Profile</h2>
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<div class="space-y-1.5">
						<Label for="profile-name">Full name</Label>
						<Input id="profile-name" bind:value={profile.name} class="h-9" />
					</div>
					<div class="space-y-1.5">
						<Label for="profile-email">Email</Label>
						<Input id="profile-email" type="email" bind:value={profile.email} class="h-9" />
					</div>
					<div class="space-y-1.5">
						<Label for="profile-title">Job title</Label>
						<Input id="profile-title" bind:value={profile.jobTitle} class="h-9" />
					</div>
					<div class="space-y-1.5">
						<Label for="profile-tz">Time zone</Label>
						<select
							id="profile-tz"
							bind:value={profile.timeZone}
							class="h-9 w-full rounded-lg border border-border bg-background px-3 text-sm"
						>
							{#each timeZones as tz (tz)}
								<option value={tz}>{tz}</option>
							{/each}
						</select>
					</div>
				</div>

				<Separator class="my-6" />

				<div class="space-y-2">
					<Button variant="link" class="h-auto p-0 text-primary">Change password</Button>
					<p class="text-xs text-muted-foreground">Account security is managed through Cogito Hub.</p>
				</div>
			</section>
		</Tabs.Content>
	</Tabs.Root>
</div>
