<script lang="ts">
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import TimetunesIcon from '$lib/cogito/components/icons/timetunesIcon.svelte';
	import MiniTimer from './MiniTimer.svelte';
	import Timer from '@lucide/svelte/icons/timer';
	import TimerReset from '@lucide/svelte/icons/timer-reset';
	import FolderKanban from '@lucide/svelte/icons/folder-kanban';
	import Tags from '@lucide/svelte/icons/tags';
	import BarChart3 from '@lucide/svelte/icons/bar-chart-3';
	import Settings from '@lucide/svelte/icons/settings';

	let { children } = $props();

	type NavItem = { href: string; label: string; icon: typeof Timer; match: (path: string) => boolean };

	const navItems: NavItem[] = [
		{ href: '/timetunes', label: 'Timer', icon: Timer, match: (p) => p === '/timetunes' },
		{
			href: '/timetunes/pomodoro',
			label: 'Pomodoro',
			icon: TimerReset,
			match: (p) => p.startsWith('/timetunes/pomodoro')
		},
		{
			href: '/timetunes/projects',
			label: 'Projects',
			icon: FolderKanban,
			match: (p) => p.startsWith('/timetunes/projects')
		},
		{ href: '/timetunes/tags', label: 'Tags', icon: Tags, match: (p) => p.startsWith('/timetunes/tags') },
		{
			href: '/timetunes/reports',
			label: 'Reports',
			icon: BarChart3,
			match: (p) => p.startsWith('/timetunes/reports')
		},
		{
			href: '/timetunes/settings',
			label: 'Settings',
			icon: Settings,
			match: (p) => p.startsWith('/timetunes/settings')
		}
	];

	let pathname = $derived($page.url.pathname);
</script>

<div data-accent="amber" class="flex min-h-full flex-col">
	<header class="shell-header sticky top-0 z-20">
		<div class="flex items-center gap-3 px-5 py-3">
			<button
				type="button"
				class="flex items-center gap-2.5 rounded-lg transition-opacity hover:opacity-80"
				onclick={() => goto('/timetunes')}
			>
				<TimetunesIcon size={28} />
				<div class="text-left">
					<h1 class="font-display text-[15px] font-semibold leading-tight tracking-tight">TimeTunes</h1>
					<p class="text-[11px] text-muted-foreground">Focus & time tracking workspace</p>
				</div>
			</button>

			<div class="ml-auto flex items-center gap-3">
				<MiniTimer />
			</div>
		</div>

		<nav class="flex items-center gap-1 overflow-x-auto px-5 pb-2.5">
			{#each navItems as item (item.href)}
				{@const Icon = item.icon}
				<button
					type="button"
					class="nav-pill"
					data-active={item.match(pathname)}
					onclick={() => goto(item.href)}
				>
					<Icon class="h-3.5 w-3.5" />
					{item.label}
				</button>
			{/each}
		</nav>
	</header>

	<main class="flex-1">
		{@render children()}
	</main>
</div>
