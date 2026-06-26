/** Subsequence + word-match highlighting for palette search feedback. */
export interface HighlightSegment {
	text: string;
	match: boolean;
}

export function fuzzyHighlight(text: string, query: string): HighlightSegment[] {
	const q = query.trim();
	if (!q) return [{ text, match: false }];

	const lower = text.toLowerCase();
	const matchIndices = new Set<number>();

	// Word matches (stronger signal)
	for (const word of q.toLowerCase().split(/\s+/).filter(Boolean)) {
		let start = 0;
		while (start < lower.length) {
			const idx = lower.indexOf(word, start);
			if (idx === -1) break;
			for (let i = idx; i < idx + word.length; i++) matchIndices.add(i);
			start = idx + 1;
		}
	}

	// Subsequence fallback (Spotlight-style)
	const compact = q.toLowerCase().replace(/\s+/g, '');
	let qi = 0;
	for (let ti = 0; ti < lower.length && qi < compact.length; ti++) {
		if (lower[ti] === compact[qi]) {
			matchIndices.add(ti);
			qi++;
		}
	}

	if (matchIndices.size === 0) return [{ text, match: false }];

	const segments: HighlightSegment[] = [];
	let buf = '';
	let active = matchIndices.has(0);

	for (let i = 0; i < text.length; i++) {
		const hit = matchIndices.has(i);
		if (hit !== active && buf) {
			segments.push({ text: buf, match: active });
			buf = '';
		}
		active = hit;
		buf += text[i];
	}
	if (buf) segments.push({ text: buf, match: active });
	return segments;
}
