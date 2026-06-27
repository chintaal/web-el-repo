/**
 * Pure coordinate helpers for the continuous-scroll PDF canvas.
 *
 * "Absolute-Y" space stacks every rendered page's pixel height into one tall
 * column, so a cut can span page boundaries. These helpers convert between a
 * page-relative position (page number + 0..1 fraction) and absolute-Y pixels.
 *
 * Harvested from the proven /tb/ankify canvas math and made dependency-free so
 * the studio canvas (and future tools) can share one implementation.
 */

/** Minimal geometry a cut needs for absolute-Y placement. */
export interface CutGeom {
	id: number;
	page_number: number;
	y: number;
	height: number;
	absolute_y?: number;
	absolute_height?: number;
}

/** Page-relative (page, fraction) → absolute-Y pixels. */
export function toAbsoluteY(pageHeights: number[], pageNumber: number, relativeY: number): number {
	let absoluteY = 0;
	for (let i = 0; i < pageNumber - 1; i++) absoluteY += pageHeights[i] || 0;
	return absoluteY + relativeY * (pageHeights[pageNumber - 1] || 0);
}

/** Absolute-Y pixels → page-relative (page, fraction). */
export function toPageCoordinates(
	pageHeights: number[],
	absoluteY: number
): { page: number; relativeY: number } {
	let accumulated = 0;
	for (let i = 0; i < pageHeights.length; i++) {
		const h = pageHeights[i] || 0;
		if (accumulated + h > absoluteY) {
			return { page: i + 1, relativeY: h > 0 ? (absoluteY - accumulated) / h : 0 };
		}
		accumulated += h;
	}
	return { page: Math.max(1, pageHeights.length), relativeY: 1 };
}

/** Absolute-Y top of a cut, falling back to page-relative when not precomputed. */
export function cutAbsoluteTop(pageHeights: number[], cut: CutGeom): number {
	return cut.absolute_y ?? toAbsoluteY(pageHeights, cut.page_number, cut.y);
}

/** Absolute-Y height of a cut, falling back to page-relative when not precomputed. */
export function cutAbsoluteHeight(pageHeights: number[], cut: CutGeom): number {
	return cut.absolute_height ?? cut.height * (pageHeights[cut.page_number - 1] || 0);
}

/** True if [startY, endY) overlaps any cut (optionally excluding one by id). */
export function checkOverlap(
	pageHeights: number[],
	cuts: CutGeom[],
	startY: number,
	endY: number,
	excludeCutId?: number
): boolean {
	for (const cut of cuts) {
		if (excludeCutId !== undefined && cut.id === excludeCutId) continue;
		const cutStart = cutAbsoluteTop(pageHeights, cut);
		const cutEnd = cutStart + cutAbsoluteHeight(pageHeights, cut);
		if (startY < cutEnd && endY > cutStart) return true;
	}
	return false;
}

/** Total pixel height of all rendered pages. */
export function totalHeight(pageHeights: number[]): number {
	return pageHeights.reduce((sum, h) => sum + (h || 0), 0);
}
