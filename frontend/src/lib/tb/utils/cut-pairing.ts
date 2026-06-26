import type { Cut } from '$lib/api/types';

export interface PairedCutsCard {
	front: Cut[];
	back: Cut[];
}

function cutSortKey(a: Cut, b: Cut): number {
	return (
		a.section_order - b.section_order ||
		a.page_number - b.page_number ||
		a.id - b.id
	);
}

function getCardIndex(cut: Cut): number | null {
	const raw = cut.extra_metadata?.card_index;
	if (typeof raw === 'number' && Number.isInteger(raw)) return raw;
	if (typeof raw === 'string' && /^-?\d+$/.test(raw)) return Number.parseInt(raw, 10);
	return null;
}

export function pairCutsIntoCards(cuts: Cut[]): PairedCutsCard[] {
	const ordered = [...cuts]
		.filter((cut) => cut.section_type !== 'exclude')
		.sort(cutSortKey);

	if (ordered.length === 0) return [];

	const explicitIndices = ordered.map(getCardIndex);
	if (explicitIndices.every((idx) => idx !== null && idx >= 0)) {
		const groups = new Map<number, PairedCutsCard>();
		for (let i = 0; i < ordered.length; i++) {
			const cut = ordered[i];
			const idx = explicitIndices[i]!;
			const group = groups.get(idx) ?? { front: [], back: [] };
			if (cut.section_type === 'front') group.front.push(cut);
			if (cut.section_type === 'back') group.back.push(cut);
			groups.set(idx, group);
		}
		return [...groups.entries()]
			.sort((a, b) => a[0] - b[0])
			.map(([, group]) => group)
			.filter((group) => group.front.length > 0);
	}

	const cards: PairedCutsCard[] = [];
	const unpairedFrontCardIndexes: number[] = [];

	for (const cut of ordered) {
		if (cut.section_type === 'front') {
			cards.push({ front: [cut], back: [] });
			unpairedFrontCardIndexes.push(cards.length - 1);
			continue;
		}

		if (cut.section_type !== 'back') continue;

		if (unpairedFrontCardIndexes.length > 0) {
			const nextCardIndex = unpairedFrontCardIndexes.shift()!;
			cards[nextCardIndex].back.push(cut);
		} else if (cards.length > 0) {
			cards[cards.length - 1].back.push(cut);
		}
	}

	return cards.filter((card) => card.front.length > 0);
}
