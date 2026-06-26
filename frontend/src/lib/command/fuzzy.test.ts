import { describe, it, expect } from 'vitest';
import { fuzzyHighlight } from './fuzzy';

describe('fuzzyHighlight', () => {
	it('returns plain text when query is empty', () => {
		expect(fuzzyHighlight('Open Library', '')).toEqual([{ text: 'Open Library', match: false }]);
	});

	it('highlights word matches', () => {
		const segs = fuzzyHighlight('Toggle theme', 'theme');
		expect(segs.some((s) => s.match && s.text === 'theme')).toBe(true);
	});

	it('highlights subsequence matches', () => {
		const segs = fuzzyHighlight('Open TimeTunes', 'ott');
		expect(segs.filter((s) => s.match).length).toBeGreaterThan(0);
	});
});
