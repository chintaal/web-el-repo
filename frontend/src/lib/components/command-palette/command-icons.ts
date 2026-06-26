import type { Component } from 'svelte';
import type { Command } from '$lib/command/command.svelte';
import BookOpen from '@lucide/svelte/icons/book-open';
import Bot from '@lucide/svelte/icons/bot';
import Brain from '@lucide/svelte/icons/brain';
import Clock from '@lucide/svelte/icons/clock';
import Compass from '@lucide/svelte/icons/compass';
import FileText from '@lucide/svelte/icons/file-text';
import Flame from '@lucide/svelte/icons/flame';
import GraduationCap from '@lucide/svelte/icons/graduation-cap';
import Home from '@lucide/svelte/icons/home';
import Layers from '@lucide/svelte/icons/layers';
import Library from '@lucide/svelte/icons/library';
import Moon from '@lucide/svelte/icons/moon';
import Plus from '@lucide/svelte/icons/plus';
import Settings from '@lucide/svelte/icons/settings';
import Sparkles from '@lucide/svelte/icons/sparkles';
import Timer from '@lucide/svelte/icons/timer';
import TrendingUp from '@lucide/svelte/icons/trending-up';
import User from '@lucide/svelte/icons/user';
import Zap from '@lucide/svelte/icons/zap';

const BY_ID: Record<string, Component> = {
	'nav.home': Home,
	'nav.library': Library,
	'nav.coachpilot': Bot,
	'nav.coursito': GraduationCap,
	'nav.timetunes': Clock,
	'nav.habitforge': Flame,
	'nav.insightbridge': TrendingUp,
	'nav.di-parser': FileText,
	'nav.cogitohub': Brain,
	'nav.zetta': Sparkles,
	'nav.account': User,
	'nav.timetunes.pomodoro': Timer,
	'nav.timetunes.projects': Layers,
	'tb.library': BookOpen,
	'action.theme': Moon,
	'action.timetunes.start-timer': Timer,
	'action.habitforge.new-habit': Plus,
	'action.tb.ankify-chapter': Layers
};

export function iconForCommand(cmd: Command): Component {
	return BY_ID[cmd.id] ?? (cmd.kind === 'navigation' ? Compass : cmd.kind === 'ai' ? Sparkles : Zap);
}
