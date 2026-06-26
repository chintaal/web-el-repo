// The app-global command registry — the spine of ⌘K. Features and surfaces
// register Commands here (in M5 via the feature manifest); the palette renders
// them ranked by recency + frequency. Generalizes the Ankify-only
// `createShortcutRegistry` into one app-wide, ranked retrieval surface.
import { goto } from '$app/navigation';
import { theme } from '$lib/stores/theme';
import { toast } from '$lib/stores/toast';

export type CommandKind = 'navigation' | 'action' | 'ai';

export interface Command {
	id: string;
	title: string;
	group?: string;
	keywords?: string;
	description?: string;
	shortcut?: string;
	kind?: CommandKind;
	enabled?: () => boolean;
	run: () => void;
}

/** Pinned quick actions shown when the palette query is empty. */
export const QUICK_ACTION_IDS = [
	'action.timetunes.start-timer',
	'action.habitforge.new-habit',
	'action.tb.ankify-chapter',
	'action.theme'
] as const;

/** Preferred group order in the palette (unknown groups sort last). */
export const GROUP_ORDER = ['Recent', 'Quick Actions', 'Navigate', 'Library', 'Actions', 'AI'] as const;

interface Usage {
	count: number;
	last: number;
}
const USAGE_KEY = 'cochpilot:cmd-usage';

function loadUsage(): Record<string, Usage> {
	if (typeof localStorage === 'undefined') return {};
	try {
		return JSON.parse(localStorage.getItem(USAGE_KEY) ?? '{}');
	} catch {
		return {};
	}
}

class CommandRegistry {
	items = $state<Command[]>([]);
	open = $state(false);
	query = $state('');
	usageTick = $state(0);
	#usage: Record<string, Usage> = loadUsage();

	register(cmd: Command | Command[]) {
		const list = Array.isArray(cmd) ? cmd : [cmd];
		for (const c of list) {
			const i = this.items.findIndex((x) => x.id === c.id);
			if (i >= 0) this.items[i] = c;
			else this.items.push(c);
		}
	}

	unregister(id: string) {
		this.items = this.items.filter((c) => c.id !== id);
	}

	openPalette() {
		this.query = '';
		this.open = true;
	}
	close() {
		this.open = false;
	}
	toggle() {
		if (this.open) this.close();
		else this.openPalette();
	}

	#usageScore(id: string): number {
		const u = this.#usage[id];
		if (!u) return 0;
		let s = Math.min(u.count, 20) * 2;
		if (Date.now() - u.last < 86_400_000) s += 6; // recency boost within 24h
		return s;
	}

	// All enabled commands, ordered by recency + frequency. Text matching is
	// delegated to the palette's underlying cmdk filter; this controls default rank.
	results = $derived.by(() => {
		void this.usageTick; // re-rank after a run
		return this.items
			.filter((c) => (c.enabled ? c.enabled() : true))
			.map((c) => ({ c, s: this.#usageScore(c.id) }))
			.sort((a, b) => b.s - a.s)
			.map((x) => x.c);
	});

	/** Top recently used commands (by last-run timestamp). */
	recent = $derived.by(() => {
		void this.usageTick;
		return this.items
			.filter((c) => (c.enabled ? c.enabled() : true))
			.map((c) => ({ c, u: this.#usage[c.id] }))
			.filter((x) => x.u && x.u.last > 0)
			.sort((a, b) => b.u!.last - a.u!.last || b.u!.count - a.u!.count)
			.slice(0, 5)
			.map((x) => x.c);
	});

	/** Pinned quick-action commands for the empty-query spotlight view. */
	quickActions = $derived.by(() =>
		QUICK_ACTION_IDS.map((id) => this.items.find((c) => c.id === id)).filter(
			(c): c is Command => !!c && (c.enabled ? c.enabled() : true)
		)
	);

	run(id: string) {
		const c = this.items.find((x) => x.id === id);
		if (!c) return;
		const u = this.#usage[id] ?? { count: 0, last: 0 };
		this.#usage[id] = { count: u.count + 1, last: Date.now() };
		this.usageTick++;
		try {
			localStorage.setItem(USAGE_KEY, JSON.stringify(this.#usage));
		} catch {
			/* online-only UI pref; ignore */
		}
		this.close();
		queueMicrotask(() => c.run());
	}
}

export const commands = new CommandRegistry();

// Built-in commands. Surface navigations beyond Home become real routes in M6.
commands.register([
	{
		id: 'nav.home',
		title: 'Go to Home',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'dashboard hub start',
		run: () => goto('/')
	},
	{
		id: 'nav.library',
		title: 'Open Library',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'books areas topics pdf',
		run: () => goto('/library')
	},
	{
		id: 'nav.coachpilot',
		title: 'Open CoachPilot',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'coaching ai rag',
		run: () => goto('/coachpilot')
	},
	{
		id: 'nav.coursito',
		title: 'Open Coursito',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'youtube video flashcards',
		run: () => goto('/coursitoagent')
	},
	{
		id: 'nav.timetunes',
		title: 'Open TimeTunes',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'time tracking timer pomodoro',
		run: () => goto('/timetunes')
	},
	{
		id: 'nav.habitforge',
		title: 'Open HabitForge',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'habits streaks',
		run: () => goto('/habitforge')
	},
	{
		id: 'nav.insightbridge',
		title: 'Open InsightBridge',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'insights trends analytics',
		description: 'Cross-app analytics and trends',
		run: () => goto('/insightbridge')
	},
	{
		id: 'nav.di-parser',
		title: 'Open Document Parser',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'di parser pdf extract',
		description: 'Parse and extract document structure',
		run: () => goto('/di-parser')
	},
	{
		id: 'nav.cogitohub',
		title: 'Open Cogito Hub',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'hub dashboard overview',
		description: 'Central hub for all Cogito apps',
		run: () => goto('/cogitohub')
	},
	{
		id: 'nav.zetta',
		title: 'Open Zetta',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'zetta notes knowledge',
		description: 'Knowledge and notes workspace',
		run: () => goto('/zetta')
	},
	{
		id: 'nav.account',
		title: 'Open Account',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'profile settings user preferences',
		description: 'Account settings and profile',
		run: () => goto('/account')
	},
	{
		id: 'nav.timetunes.pomodoro',
		title: 'Open Pomodoro Timer',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'pomodoro focus timer timetunes',
		description: 'TimeTunes focus timer',
		run: () => goto('/timetunes/pomodoro')
	},
	{
		id: 'nav.timetunes.projects',
		title: 'Open TimeTunes Projects',
		group: 'Navigate',
		kind: 'navigation',
		keywords: 'projects time tracking timetunes',
		description: 'Manage time-tracking projects',
		run: () => goto('/timetunes/projects')
	},
	{
		id: 'action.timetunes.start-timer',
		title: 'Start timer',
		group: 'Quick Actions',
		kind: 'action',
		keywords: 'pomodoro focus timetunes clock',
		description: 'Jump to TimeTunes and start a focus session',
		shortcut: '⌘⇧T',
		run: () => goto('/timetunes/pomodoro')
	},
	{
		id: 'action.habitforge.new-habit',
		title: 'New habit',
		group: 'Quick Actions',
		kind: 'action',
		keywords: 'habitforge create add streak',
		description: 'Create a new habit in HabitForge',
		shortcut: '⌘⇧H',
		run: () => {
			goto('/habitforge');
			toast.info('Open HabitForge to create a new habit');
		}
	},
	{
		id: 'action.tb.ankify-chapter',
		title: 'Ankify chapter',
		group: 'Quick Actions',
		kind: 'action',
		keywords: 'anki flashcards cards chapter textbook',
		description: 'Generate flashcards from the current chapter',
		run: () => {
			// TODO: wire to active book/chapter context from book workspace store
			toast.info('Open a book chapter to ankify — context-aware routing coming soon');
			goto('/library');
		}
	},
	{
		id: 'action.theme',
		title: 'Toggle theme',
		group: 'Actions',
		kind: 'action',
		keywords: 'dark light mode appearance',
		description: 'Switch between light and dark mode',
		run: () => theme.toggle()
	}
]);
