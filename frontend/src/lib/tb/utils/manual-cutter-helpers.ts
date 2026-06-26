import type { Cut } from '$lib/api/types';
import type { RegionAnnotation, RegionPoint } from '$lib/tb/types/manual-cutter';
import { mergeManualCutterMeta } from '$lib/tb/types/manual-cutter';

/** Build one full-page cut per page for the manual cutter pipeline. */
export function buildPageCuts(
	bookId: number,
	totalPages: number,
	existingCount: number
): Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'>[] {
	return Array.from({ length: totalPages }, (_, i) => ({
		book_id: bookId,
		page_number: i + 1,
		x: 0,
		y: 0,
		width: 1,
		height: 1,
		section_type: 'front' as const,
		section_order: existingCount + i,
		card_type: 'manual-card',
		origin_module: 'manual-cutter',
		extra_metadata: {
			pipeline_mode: 'manual-cutter',
			card_index: existingCount + i,
			annotation_complete: false
		}
	}));
}

export function regionBoundingBox(points: RegionPoint[]): RegionPoint & { width: number; height: number } {
	if (points.length === 0) return { x: 0, y: 0, width: 0, height: 0 };
	const xs = points.map((p) => p.x);
	const ys = points.map((p) => p.y);
	const minX = Math.min(...xs);
	const minY = Math.min(...ys);
	const maxX = Math.max(...xs);
	const maxY = Math.max(...ys);
	return { x: minX, y: minY, width: maxX - minX, height: maxY - minY };
}

/** SVG polygon points string from normalized coords and display size. */
export function regionToSvgPoints(region: RegionAnnotation, w: number, h: number): string {
	return region.points.map((p) => `${p.x * w},${p.y * h}`).join(' ');
}

/** Clip-path CSS for non-rectangular preview overlays. */
export function regionToClipPath(region: RegionAnnotation): string {
	const pts = region.points.map((p) => `${p.x * 100}% ${p.y * 100}%`).join(', ');
	if (region.shape === 'rectangle' && region.points.length >= 2) {
		const box = regionBoundingBox(region.points);
		return `inset(${box.y * 100}% ${(1 - box.x - box.width) * 100}% ${(1 - box.y - box.height) * 100}% ${box.x * 100}%)`;
	}
	return `polygon(${pts})`;
}

/** Normalize pixel coords within an element to [0,1]. */
export function normalizePoint(
	px: number,
	py: number,
	rect: DOMRect
): RegionPoint {
	return {
		x: Math.max(0, Math.min(1, px / rect.width)),
		y: Math.max(0, Math.min(1, py / rect.height))
	};
}

/** Apply Q/A bounding boxes as front/back sibling cuts for export compatibility. */
export function buildExportCutsFromRegions(
	cut: Cut,
	bookId: number
): { frontUpdates: Partial<Cut>; backCut: Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'> | null } {
	const meta = cut.extra_metadata as Record<string, unknown> | undefined;
	const qa = meta?.qa_regions as { question?: RegionAnnotation; answer?: RegionAnnotation } | undefined;
	if (!qa?.question || !qa?.answer) {
		return { frontUpdates: {}, backCut: null };
	}

	const qBox = regionBoundingBox(qa.question.points);
	const aBox = regionBoundingBox(qa.answer.points);
	const cardIndex =
		typeof meta?.card_index === 'number' ? meta.card_index : cut.section_order;

	const frontUpdates: Partial<Cut> = {
		x: cut.x + qBox.x * cut.width,
		y: cut.y + qBox.y * cut.height,
		width: qBox.width * cut.width,
		height: qBox.height * cut.height,
		section_type: 'front',
		extra_metadata: mergeManualCutterMeta(cut, { annotation_complete: true, card_index: cardIndex })
	};

	const backCut: Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'> = {
		book_id: bookId,
		page_number: cut.page_number,
		x: cut.x + aBox.x * cut.width,
		y: cut.y + aBox.y * cut.height,
		width: aBox.width * cut.width,
		height: aBox.height * cut.height,
		section_type: 'back',
		section_order: cut.section_order,
		card_type: 'manual-card',
		origin_module: 'manual-cutter',
		extra_metadata: {
			pipeline_mode: 'manual-cutter',
			card_index: cardIndex,
			annotation_complete: true,
			qa_regions: { answer: qa.answer }
		}
	};

	return { frontUpdates, backCut };
}
