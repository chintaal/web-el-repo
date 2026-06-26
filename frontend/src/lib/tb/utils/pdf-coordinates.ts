/**
 * Pure coordinate transforms for a vertically-stacked PDF page layout.
 *
 * All functions take pageHeights[] as an explicit argument so they remain
 * testable and reusable across auto-cutter, ankify, and pdf-cutter routes.
 */

import type { ProposedCut, SeedExample } from '$lib/api/client';

/** Convert page-local y in [0, 1] to absolute Y in the stacked PDF content. */
export function toAbsoluteY(pageHeights: number[], pageNumber: number, relativeY: number): number {
	let absoluteY = 0;
	for (let i = 0; i < pageNumber - 1; i++) {
		absoluteY += pageHeights[i] || 0;
	}
	return absoluteY + (relativeY * (pageHeights[pageNumber - 1] || 0));
}

/** Inverse of toAbsoluteY: absolute pixel Y → { page, relativeY }. */
export function toPageCoordinates(
	pageHeights: number[],
	absoluteY: number,
): { page: number; relativeY: number } {
	let accumulated = 0;
	for (let i = 0; i < pageHeights.length; i++) {
		const pageHeight = pageHeights[i] || 0;
		if (accumulated + pageHeight > absoluteY) {
			return { page: i + 1, relativeY: (absoluteY - accumulated) / pageHeight };
		}
		accumulated += pageHeight;
	}
	return { page: pageHeights.length, relativeY: 1 };
}

/**
 * Split one absolute-Y selection into per-page regions for the learning API.
 * Each region uses page-local normalised coordinates (x, y, width, height in [0, 1]).
 */
export function absoluteRangeToRegions(
	pageHeights: number[],
	absoluteStart: number,
	absoluteEnd: number,
	label: SeedExample['label'],
): SeedExample[] {
	const { page: startPage, relativeY: startRelY } = toPageCoordinates(pageHeights, absoluteStart);
	const { page: endPage, relativeY: endRelY } = toPageCoordinates(pageHeights, absoluteEnd);
	const out: SeedExample[] = [];
	for (let p = startPage; p <= endPage; p++) {
		const y = p === startPage ? startRelY : 0;
		const endRel = p === endPage ? endRelY : 1;
		const h = Math.min(1 - y, endRel - y);
		if (h > 0.005) {
			out.push({ page_number: p, x: 0, y, width: 1, height: h, label });
		}
	}
	return out;
}

/**
 * Recompute absolute pixel positions from page-relative coordinates using
 * the frontend's actual rendered page heights (not backend PDF points).
 * Returns a new array — does not mutate the input.
 */
export function recalculateCutPositions(cuts: ProposedCut[], pageHeights: number[]): ProposedCut[] {
	return cuts.map((cut) => {
		const absY = toAbsoluteY(pageHeights, cut.page_number, cut.y);
		const hasSpan = cut.end_page != null && cut.end_y != null;
		return {
			...cut,
			absolute_y: absY,
			absolute_height: hasSpan
				? toAbsoluteY(pageHeights, cut.end_page!, cut.end_y!) - absY
				: cut.height * (pageHeights[cut.page_number - 1] || 0),
		};
	});
}
