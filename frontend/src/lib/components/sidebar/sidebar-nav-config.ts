import type { Component } from 'svelte';
import Home from '@lucide/svelte/icons/home';
import BookOpen from '@lucide/svelte/icons/book-open';
import ScanText from '@lucide/svelte/icons/scan-text';
import Sparkles from '@lucide/svelte/icons/sparkles';
import Youtube from '@lucide/svelte/icons/youtube';
import Timer from '@lucide/svelte/icons/timer';
import Target from '@lucide/svelte/icons/target';
import LineChart from '@lucide/svelte/icons/line-chart';
import Settings from '@lucide/svelte/icons/settings';

export interface SidebarNavItem {
	id: string;
	href: string;
	label: string;
	icon: Component;
	match: (pathname: string) => boolean;
	/** Key into sidebarLiveState for live badges / pulse indicators */
	liveStateKey?: string;
}

export const libraryNavItems: SidebarNavItem[] = [
	{
		id: 'home',
		href: '/',
		label: 'Home',
		icon: Home,
		match: (p) => p === '/'
	},
	{
		id: 'library',
		href: '/library',
		label: 'Library',
		icon: BookOpen,
		match: (p) => p.startsWith('/library') || p.startsWith('/tb/')
	}
];

export const toolsNavItems: SidebarNavItem[] = [
	{
		id: 'doc-parser',
		href: '/di-parser',
		label: 'Doc Parser',
		icon: ScanText,
		match: (p) => p.startsWith('/di-parser')
	}
];

export const appsNavItems: SidebarNavItem[] = [
	{
		id: 'coachpilot',
		href: '/coachpilot',
		label: 'CoachPilot',
		icon: Sparkles,
		match: (p) => p.startsWith('/coachpilot')
	},
	{
		id: 'coursito',
		href: '/coursitoagent',
		label: 'Coursito',
		icon: Youtube,
		match: (p) => p.startsWith('/coursito')
	},
	{
		id: 'timetunes',
		href: '/timetunes',
		label: 'TimeTunes',
		icon: Timer,
		match: (p) => p.startsWith('/timetunes'),
		liveStateKey: 'timetunes'
	},
	{
		id: 'habitforge',
		href: '/habitforge',
		label: 'HabitForge',
		icon: Target,
		match: (p) => p.startsWith('/habitforge')
	},
	{
		id: 'insightbridge',
		href: '/insightbridge',
		label: 'InsightBridge',
		icon: LineChart,
		match: (p) => p.startsWith('/insightbridge')
	}
];

export const accountNavItems: SidebarNavItem[] = [
	{
		id: 'account-settings',
		href: '/account',
		label: 'Settings',
		icon: Settings,
		match: (p) => p.startsWith('/account')
	}
];
