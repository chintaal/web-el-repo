import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('$app/navigation', () => ({
	goto: vi.fn()
}));

vi.mock('$lib/stores/theme', () => ({
	theme: { toggle: vi.fn() }
}));

vi.mock('$lib/stores/toast', () => ({
	toast: { info: vi.fn() }
}));

import { commands, type Command } from './command.svelte';

/** Mirrors CommandPalette cmdk item values for fuzzy text matching. */
function filterByQuery(items: Command[], query: string): Command[] {
	const q = query.trim().toLowerCase();
	if (!q) return items;
	return items.filter((c) => `${c.title} ${c.keywords ?? ''}`.toLowerCase().includes(q));
}

describe('CommandRegistry', () => {
	const testIds: string[] = [];

	beforeEach(() => {
		localStorage.clear();
		commands.close();
		commands.query = '';
	});

	afterEach(() => {
		for (const id of testIds) commands.unregister(id);
		testIds.length = 0;
	});

	function registerTest(cmd: Command) {
		testIds.push(cmd.id);
		commands.register(cmd);
	}

	it('registers new commands and replaces existing ids', async () => {
		const runA = vi.fn();
		const runB = vi.fn();

		registerTest({ id: 'test.register', title: 'First', run: runA });
		registerTest({ id: 'test.register', title: 'Updated', run: runB });

		const item = commands.items.find((c) => c.id === 'test.register');
		expect(item?.title).toBe('Updated');

		commands.run('test.register');
		await new Promise<void>((resolve) => queueMicrotask(resolve));
		expect(runA).not.toHaveBeenCalled();
		expect(runB).toHaveBeenCalled();
	});

	it('unregisters commands by id', () => {
		registerTest({ id: 'test.remove', title: 'Remove me', run: vi.fn() });
		expect(commands.items.some((c) => c.id === 'test.remove')).toBe(true);

		commands.unregister('test.remove');
		testIds.pop();
		expect(commands.items.some((c) => c.id === 'test.remove')).toBe(false);
	});

	it('ranks frequently used commands ahead of unused ones in results', () => {
		registerTest({ id: 'test.rank.a', title: 'Alpha', run: vi.fn() });
		registerTest({ id: 'test.rank.b', title: 'Beta', run: vi.fn() });

		commands.run('test.rank.b');
		commands.run('test.rank.b');
		commands.run('test.rank.b');

		const ids = commands.results.map((c) => c.id);
		expect(ids.indexOf('test.rank.b')).toBeLessThan(ids.indexOf('test.rank.a'));
	});

	it('returns keyword matches first when filtering like the palette cmdk layer', () => {
		registerTest({
			id: 'test.fuzzy.home',
			title: 'Go to Home',
			keywords: 'dashboard library start',
			run: vi.fn()
		});
		registerTest({
			id: 'test.fuzzy.theme',
			title: 'Toggle theme',
			keywords: 'dark light mode appearance',
			run: vi.fn()
		});

		const testItems = commands.items.filter((c) => c.id.startsWith('test.fuzzy.'));
		const matches = filterByQuery(testItems, 'dark');
		expect(matches).toHaveLength(1);
		expect(matches[0]?.id).toBe('test.fuzzy.theme');
	});

	it('excludes disabled commands from results', () => {
		registerTest({
			id: 'test.disabled',
			title: 'Hidden command',
			enabled: () => false,
			run: vi.fn()
		});

		expect(commands.results.some((c) => c.id === 'test.disabled')).toBe(false);
	});

	it('opens, closes, and toggles the palette', () => {
		expect(commands.open).toBe(false);

		commands.openPalette();
		expect(commands.open).toBe(true);
		expect(commands.query).toBe('');

		commands.close();
		expect(commands.open).toBe(false);

		commands.toggle();
		expect(commands.open).toBe(true);
		commands.toggle();
		expect(commands.open).toBe(false);
	});

	it('tracks recent commands by last-run timestamp', async () => {
		registerTest({ id: 'test.recent.a', title: 'A', run: vi.fn() });
		registerTest({ id: 'test.recent.b', title: 'B', run: vi.fn() });

		commands.run('test.recent.a');
		await new Promise((r) => setTimeout(r, 2));
		commands.run('test.recent.b');

		const ids = commands.recent.map((c) => c.id);
		expect(ids[0]).toBe('test.recent.b');
		expect(ids).toContain('test.recent.a');
	});

	it('exposes pinned quick actions', () => {
		expect(commands.quickActions.some((c) => c.id === 'action.timetunes.start-timer')).toBe(true);
		expect(commands.quickActions.some((c) => c.id === 'action.habitforge.new-habit')).toBe(true);
	});
});
