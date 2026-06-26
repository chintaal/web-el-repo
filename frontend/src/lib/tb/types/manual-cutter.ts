import type { Cut } from '$lib/api/types';

/** Shape tools matching desktop snipping tools. */
export type RegionShape = 'rectangle' | 'polygon' | 'triangle';

export type RegionRole = 'question' | 'answer';

export interface RegionPoint {
	x: number;
	y: number;
}

/** Normalized [0,1] coordinates relative to the cut image bounds. */
export interface RegionAnnotation {
	shape: RegionShape;
	points: RegionPoint[];
}

export interface ManualCutterQaRegions {
	question?: RegionAnnotation;
	answer?: RegionAnnotation;
}

export interface ManualCutterMetadata {
	pipeline_mode: 'manual-cutter';
	qa_regions?: ManualCutterQaRegions;
	deck_path?: string;
	card_index?: number;
	annotation_complete?: boolean;
}

export type ManualCutterStep = 'cut' | 'annotate' | 'organize' | 'export';

export function getManualCutterMeta(cut: Cut): ManualCutterMetadata | null {
	const meta = cut.extra_metadata;
	if (!meta || meta.pipeline_mode !== 'manual-cutter') return null;
	return meta as unknown as ManualCutterMetadata;
}

export function isManualCutterCut(cut: Cut): boolean {
	return cut.origin_module === 'manual-cutter' || getManualCutterMeta(cut) !== null;
}

export function isCutFullyAnnotated(cut: Cut): boolean {
	const meta = getManualCutterMeta(cut);
	if (!meta?.qa_regions) return false;
	return !!meta.qa_regions.question && !!meta.qa_regions.answer;
}

export function mergeManualCutterMeta(
	cut: Cut,
	partial: Partial<ManualCutterMetadata>
): Record<string, unknown> {
	const existing = (cut.extra_metadata ?? {}) as Record<string, unknown>;
	return {
		...existing,
		pipeline_mode: 'manual-cutter',
		...partial
	};
}
