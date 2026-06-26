/**
 * Pure helpers for the auto-cutter workflow.
 *
 * Everything here is free of Svelte reactivity and DOM references,
 * making it testable and reusable from any component or store.
 */

import type { ChapterTreeNode, ProposedCut, HeadingAnchor, AcceptCutItem } from '$lib/api/client';

// ── Tree traversal ──────────────────────────────

export function flattenTree(nodes: ChapterTreeNode[]): ChapterTreeNode[] {
	const result: ChapterTreeNode[] = [];
	for (const n of nodes) {
		result.push(n);
		if (n.children?.length) result.push(...flattenTree(n.children));
	}
	return result;
}

export function buildHeadingPath(node: ChapterTreeNode, headings: ChapterTreeNode[]): string {
	const parts: string[] = [];
	const flat = flattenTree(headings);
	let current: ChapterTreeNode | undefined = node;
	while (current) {
		parts.unshift(current.title);
		current = current.parent_id ? flat.find(h => h.id === current!.parent_id) : undefined;
	}
	return parts.join(' > ');
}

export function buildAnchors(headings: ChapterTreeNode[], selectedIds: Set<number>): HeadingAnchor[] {
	const selected = flattenTree(headings).filter(h => selectedIds.has(h.id));
	const sorted = selected.sort((a, b) => a.start_page - b.start_page || a.order - b.order);
	return sorted.map(h => ({
		chapter_id: h.id,
		page_number: h.start_page,
		y_position: 0.0,
		title: h.title,
		level: h.level,
		heading_path: buildHeadingPath(h, headings),
		confidence: h.confidence,
		detection_source: h.source,
	}));
}

// ── Post-generation ─────────────────────────────

/**
 * Default acceptance policy applied after every generation workflow.
 * Keeps obvious front (question) cuts and recommended back (answer) cuts.
 */
export function applyAutoAcceptPolicy(cuts: ProposedCut[]): {
	acceptedIds: Set<string>;
	rejectedIds: Set<string>;
} {
	const autoAccept = cuts.filter(
		c => c.section_type === 'front' || (c.section_type === 'back' && c.suitability_label === 'recommended')
	);
	return {
		acceptedIds: new Set(autoAccept.map(c => c.temp_id)),
		rejectedIds: new Set(),
	};
}

// ── Save payload ────────────────────────────────

export function buildSavePayload(cuts: ProposedCut[], acceptedIds: Set<string>): AcceptCutItem[] {
	return cuts
		.filter(c => acceptedIds.has(c.temp_id))
		.map(c => ({
			temp_id: c.temp_id,
			page_number: c.page_number,
			x: c.x,
			y: c.y,
			width: c.width,
			height: c.height,
			absolute_y: c.absolute_y,
			absolute_height: c.absolute_height,
			section_type: c.section_type,
			section_order: c.section_order,
			heading_path: c.heading_path,
		}));
}

// ── Per-page cut segments ───────────────────────

export interface CutSegment {
	cut: ProposedCut;
	pageNumber: number;
	yStart: number;  // 0-1 normalised on this page
	yEnd: number;    // 0-1 normalised on this page
	isFirst: boolean; // show badges only on first segment
}

/**
 * For a given page, return all cut segments that overlap it.
 * Multi-page cuts get split into per-page slices, each using
 * percentage coordinates that are independent of pixel heights.
 */
export function getCutSegments(cuts: ProposedCut[], pageNumber: number): CutSegment[] {
	const segments: CutSegment[] = [];
	for (const cut of cuts) {
		const startPage = cut.page_number;
		const endPage = cut.end_page ?? cut.page_number;
		const endY = cut.end_y ?? Math.min(cut.y + cut.height, 1.0);
		if (pageNumber < startPage || pageNumber > endPage) continue;

		let yStart = 0;
		let yEnd = 1;
		if (pageNumber === startPage) yStart = cut.y;
		if (pageNumber === endPage) yEnd = endY;

		if (yEnd <= yStart) continue;

		segments.push({ cut, pageNumber, yStart, yEnd, isFirst: pageNumber === startPage });
	}
	return segments;
}

// ── Excluded pages ──────────────────────────────

export function getExcludedPages(headings: ChapterTreeNode[]): Set<number> {
	const pages = new Set<number>();
	for (const ch of flattenTree(headings)) {
		if (ch.excluded) {
			for (let p = ch.start_page; p <= ch.end_page; p++) pages.add(p);
		}
	}
	return pages;
}
