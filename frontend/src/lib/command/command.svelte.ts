// The app-global command registry — the spine of ⌘K. Features and surfaces
// register Commands here (in M5 via the feature manifest); the palette renders
// them ranked by recency + frequency. Generalizes the Ankify-only
// `createShortcutRegistry` into one app-wide, ranked retrieval surface.
import { goto } from '$app/navigation';
import { theme } from '$lib/stores/theme';

export type CommandKind = 'navigation' | 'action' | 'ai';

export interface Command {
	id: string;
	title: string;
	group?: string;
	keywords?: string;
	shortcut?: string;
	kind?: CommandKind;
	enabled?: () => boolean;
	run: () => void;
}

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
		run: () => goto('/insightbridge')
	},
	{
		id: 'action.theme',
		title: 'Toggle theme',
		group: 'Actions',
		kind: 'action',
		keywords: 'dark light mode appearance',
		run: () => theme.toggle()
	}
]);
