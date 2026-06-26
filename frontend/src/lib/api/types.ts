/**
 * Shared API types for the Textbook Tools frontend.
 * Imported internally by client.ts and re-exported from there so all
 * existing `import type { … } from '$lib/api/client'` imports continue to work.
 */

export interface DeckDownload {
	blob: Blob;
	filename: string;
}

// ── Library Types ──────────────────────────────

export interface Area {
	id: number;
	name: string;
	description?: string;
	icon?: string;
	color?: string;
	sort_order: number;
	created_at: string;
	updated_at?: string;
	topics?: TopicBrief[];
}

export interface TopicBrief {
	id: number;
	name: string;
	icon?: string;
	color?: string;
	sort_order: number;
	book_count: number;
}

export interface Topic {
	id: number;
	area_id: number;
	name: string;
	description?: string;
	icon?: string;
	color?: string;
	sort_order: number;
	created_at: string;
	updated_at?: string;
	books?: BookBriefInTopic[];
}

export interface BookBriefInTopic {
	id: number;
	title: string;
	author?: string;
	total_pages: number;
	file_size: number;
}

export interface Book {
	id: number;
	title: string;
	author?: string;
	description?: string;
	type?: string;
	topic_id?: number;
	file_name: string;
	cover_image_path?: string;
	total_pages: number;
	file_size: number;
	chapter_count: number;
	card_count: number;
	notes?: string;
	created_at: string;
	updated_at?: string;
}

export interface BookDetail extends Book {
	file_path: string;
	cuts_count: number;
}

export interface Cut {
	id: number;
	book_id: number;
	page_number: number;
	x: number;
	y: number;
	width: number;
	height: number;
	absolute_y?: number;
	absolute_height?: number;
	section_type: 'front' | 'back' | 'exclude';
	section_order: number;
	card_type: string;
	front_text?: string;
	back_text?: string;
	tags?: string;
	label?: string;
	origin_module?: string;
	extra_metadata?: Record<string, unknown>;
	version: number;
	created_at: string;
	updated_at?: string;
}

export interface Chapter {
	id: number;
	book_id: number;
	parent_id?: number;
	title: string;
	start_page: number;
	end_page: number;
	toc_page_number?: number;
	level: number;
	level_label: string;
	order: number;
	confidence: number;
	source: string;
	status: string;
	split_file_path?: string;
	markdown_path?: string;
	page_count: number;
	global_index?: number;
	local_index?: string;
	verification_status?: string;
	excluded: boolean;
	exclusion_reason?: string;
	slug?: string;
	topic_tree_json?: Record<string, unknown>;
	notes?: string;
	card_count: number;
	processing_status: string;
	processing_error?: string;
	created_at: string;
	updated_at?: string;
}

export interface ChapterTreeNode extends Chapter {
	children: ChapterTreeNode[];
}

export interface ChapterStats {
	total: number;
	by_level: Record<string, number>;
	split_count: number;
	excluded_count: number;
	avg_confidence: number;
	avg_pages_per_chapter: number;
	max_depth: number;
}

export interface DetectionStatus {
	book_id: number;
	book_title: string;
	total_pages: number;
	toc_detected: boolean;
	toc_pages: number[];
	chapters_detected: number;
	page_offset: number;
	detection_method: string;
	overall_confidence: number;
	level_stats: Record<string, number>;
	chapters: Chapter[];
}

export type DetectionMode = 'auto' | 'markdown' | 'legacy' | 'legacy_index';

export interface DIEngineInfo {
	name: string;
	version?: string | null;
	available: boolean;
	role: string;
	error?: string | null;
}

export interface DIEngineHeading {
	title: string;
	level: number;
	confidence: number;
	source: string;
	span: {
		page: number;
		start_y: number;
		end_y: number;
	};
}

export interface DICompareResponse {
	book_id: number;
	file_name: string;
	document: {
		document_id: string;
		file_name: string;
		content_hash: string;
		page_count: number;
		has_text_layer: boolean;
		avg_chars_per_page: number;
		is_likely_scanned: boolean;
		parsers_used: string[];
		ocr_used: boolean;
		elapsed_ms: number;
	};
	engines: DIEngineInfo[];
	headings_by_engine: Record<string, DIEngineHeading[]>;
	figures_by_engine: Record<string, unknown[]>;
	agreement: Record<string, number>;
}

export interface DIParseSpan {
	page: number;
	start_y: number;
	end_y: number;
}

export interface DITopicNode {
	id: string;
	title: string;
	numbering?: string | null;
	level: number;
	span_start: DIParseSpan;
	span_end?: DIParseSpan | null;
	children: DITopicNode[];
	confidence: number;
}

export interface DIChapterCut {
	heading: string;
	level: number;
	start_page: number;
	end_page?: number | null;
	confidence: number;
}

export interface DIRawBlock {
	page: number;
	bbox: { x: number; y: number; w: number; h: number };
	text: string;
	/** Block kind: heading | paragraph | list_item | caption | image | table | formula | footnote | header | footer | other */
	kind: string;
	source: string;
	raw_level?: number | null;
	font_size?: number | null;
	is_bold: boolean;
	confidence: number;
}

export interface DIParseResponse {
	document: {
		document_id: string;
		file_name: string;
		page_count: number;
		has_text_layer: boolean;
		is_likely_scanned: boolean;
		parsers_used: string[];
		ocr_used: boolean;
		elapsed_ms: number;
	};
	topic_tree: DITopicNode[];
	chapter_cuts: DIChapterCut[];
	per_engine_topic_trees: Record<string, DITopicNode[]>;
	per_engine_blocks: Record<string, DIRawBlock[]>;
	strict_mode_ok: boolean;
	required_parsers: string[];
	missing: {
		parsers_used?: string[];
		per_engine_topic_trees?: string[];
		per_engine_blocks?: string[];
	};
	parser_engine_errors: Record<string, string>;
	raw_parser_payloads: Record<string, { status_code?: number; payload?: unknown; error?: string }>;
	raw_parser_markdown: Record<string, string>;
	processed_markdown: Record<string, string>;
}

export interface ChapterSplitResponse {
	book_id: number;
	book_title: string;
	chapters_split: number;
	total_chapters: number;
	output_directory: string;
}

export interface VerifyResult {
	chapter_id: number;
	title: string;
	status: 'verified' | 'mismatch' | 'error';
	expected_pages: number;
	actual_pages?: number;
	first_page_match?: number;
	detail: string;
}

export interface VerifyResponse {
	book_id: number;
	verified: number;
	mismatched: number;
	errors: number;
	results: VerifyResult[];
}

export interface MergeBackResponse {
	book_id: number;
	merged_count: number;
	output_path: string;
	total_pages: number;
}

export interface HierarchyExport {
	book: {
		id: number;
		title: string;
		file_name: string;
		total_pages: number;
	};
	hierarchy: ChapterTreeNode[];
	stats: Record<string, number>;
}

export interface OcrStatus {
	book_id: number;
	is_scanned: boolean;
	image_page_ratio: number;
	available_backends: string[];
	ocr_recommended: boolean;
}

export interface OcrExtractResult {
	book_id: number;
	backend: string;
	pages_processed: number;
	pages: Record<string, string>;
	message?: string;
}

// ── Auto Cutter Types ──────────────────────────────

export interface HeadingAnchor {
	chapter_id?: number;
	page_number: number;
	y_position: number;
	title: string;
	level: number;
	heading_path: string;
	confidence?: number;
	font_score?: number;
	spacing_score?: number;
	numbering_score?: number;
	book_consistency_score?: number;
	detection_source?: string;
}

/** Body options for POST /tb/auto-cutter/generate (reliable pipeline + modes). */
export interface GenerateAutoCutsOptions {
	protectFigures?: boolean;
	protectTables?: boolean;
	/** Merge layout-learner detections with anchors when a model exists. */
	useLearnedModel?: boolean;
	useQuestionDetection?: boolean;
	/** Replace anchors with font-based section detection across the book. */
	useAutoSegment?: boolean;
	useHybridExtraction?: boolean;
	/** Two-stage boundary engine (semantic merges); recommended with reliable pipeline. */
	useTwoStageCuts?: boolean;
	/**
	 * Chapter-aware segmentation, non-overlapping partition, figure cards, etc.
	 * Disabled automatically when useQuestionDetection is true.
	 */
	useReliablePipeline?: boolean;
}

export interface ProposedCut {
	temp_id: string;
	page_number: number;
	x: number;
	y: number;
	width: number;
	height: number;
	absolute_y: number;
	absolute_height: number;
	section_type: 'front' | 'back' | 'exclude';
	section_order: number;
	content_type: string;
	suitability_score: number;
	suitability_label: 'recommended' | 'too_large' | 'split_further' | 'excluded';
	heading_path: string;
	card_index: number;
	keywords: string[];
	text_preview: string;
	semantic_type?: string;
	semantic_confidence?: number;
	mixed_content?: boolean;
	front_text?: string;
	back_text?: string;
	heading_confidence?: number;
	heading_font_score?: number;
	heading_spacing_score?: number;
	heading_numbering_score?: number;
	heading_book_consistency_score?: number;
	heading_detection_source?: string;
	/** When region spans pages; end of span. */
	end_page?: number;
	end_y?: number;
}

export interface AutoCutGenerateResponse {
	book_id: number;
	total_proposed: number;
	card_count: number;
	front_count: number;
	back_count: number;
	excluded_count: number;
	recommended_count: number;
	too_large_count: number;
	cuts: ProposedCut[];
}

export interface AcceptCutItem {
	temp_id: string;
	page_number: number;
	x: number;
	y: number;
	width: number;
	height: number;
	absolute_y?: number;
	absolute_height?: number;
	section_type: 'front' | 'back' | 'exclude';
	section_order: number;
	tags?: string;
	heading_path: string;
}

export interface AcceptCutsResponse {
	book_id: number;
	cuts_created: number;
	cut_ids: number[];
}

export interface SuggestHeadingsResponse {
	book_id: number;
	headings: ChapterTreeNode[];
}

export interface LearnResponse {
	success: boolean;
	examples_used: number;
	headings_detected: number;
}

/** User-drawn region on the PDF for calibration (normalized 0–1). */
export interface SeedExample {
	page_number: number;
	x: number;
	y: number;
	width: number;
	height: number;
	label: 'heading' | 'content' | 'exclude';
}

// ── CV Auto Cards Maker Types ──────────────────────

/** Region on a PDF page for positive/negative heading guidance (normalized 0–1). */
export interface CVExampleRegion {
	page_number: number;
	x: number;
	y: number;
	width: number;
	height: number;
}

/** Visual reasoning trace for a CV heading detection. */
export interface CVVisualReasoning {
	font_size_ratio: number;
	is_bold: boolean;
	whitespace_above: number;
	whitespace_below: number;
	block_isolation: number;
	horizontal_alignment: string;
	indentation_px: number;
	bbox_width_ratio: number;
	short_text: boolean;
	numbered_prefix: boolean;
	all_caps: boolean;
	color_differs: boolean;
	matched_positive_example: boolean;
	matched_negative_example: boolean;
	signals_summary: string;
}

/** A heading detected by the CV engine. */
export interface CVHeading {
	page_number: number;
	y_start: number;
	y_end: number;
	text: string;
	level: number;
	confidence: number;
	font_size: number;
	is_bold: boolean;
	detection_source: string;
	reasoning: CVVisualReasoning;
}

export interface CVDetectResponse {
	book_id: number;
	total_headings: number;
	headings: CVHeading[];
	level_counts: Record<string, number>;
}

/** A proposed card from the CV engine (heading + content span). */
export interface CVCard {
	temp_id: string;
	card_index: number;
	heading_page: number;
	heading_y_start: number;
	heading_y_end: number;
	heading_text: string;
	heading_level: number;
	heading_confidence: number;
	heading_detection_source: string;
	reasoning: CVVisualReasoning;
	content_start_page: number;
	content_start_y: number;
	content_end_page: number;
	content_end_y: number;
	content_preview: string;
	section_type: string;
	section_order: number;
	suitability_score: number;
	suitability_label: string;
	heading_path: string;
}

export interface CVGenerateResponse {
	book_id: number;
	total_cards: number;
	headings_detected: number;
	cards: CVCard[];
	level_counts: Record<string, number>;
}

export interface CVUploadExamplesResponse {
	success: boolean;
	positive_profiles: number;
	negative_profiles: number;
}

export interface CVAcceptCutItem {
	temp_id: string;
	page_number: number;
	x: number;
	y: number;
	width: number;
	height: number;
	absolute_y?: number;
	absolute_height?: number;
	section_type: 'front' | 'back' | 'exclude';
	section_order: number;
	tags?: string;
	heading_path: string;
	front_text?: string;
	back_text?: string;
}

export interface CVAcceptResponse {
	book_id: number;
	cuts_created: number;
	cut_ids: number[];
}

// ── Universal Cuts Types ───────────────────────

export interface CutBatchUpdateItem {
	id: number;
	updates: Partial<Pick<Cut, 'x' | 'y' | 'width' | 'height' | 'absolute_y' | 'absolute_height' |
		'page_number' | 'section_type' | 'section_order' | 'card_type' | 'front_text' | 'back_text' |
		'tags' | 'label' | 'origin_module' | 'extra_metadata'>>;
	expected_version?: number;
}

// ── Cards (persistent flashcard entities) ──────────

export interface Card {
	id: number;
	book_id: number;
	chapter_id: number;
	card_name: string;
	front?: string;
	back?: string;
	image_path?: string;
	card_type: string;
	source_reference?: string;
	topic_key?: string;
	difficulty?: number;
	order: number;
	created_at: string;
	updated_at?: string;
}

// ---------------------------------------------------------------------------
// Knowledge Tree (new PDF tree-cutter)
// Mirrors backend/app/modules/tb/schemas/tree.py. Coordinates are normalized
// 0–1 [x0, y0, x1, y1]; page numbers are 1-indexed.
// ---------------------------------------------------------------------------

export type TreeBlockRole =
	| 'paragraph' | 'figure' | 'figure_caption' | 'table_caption'
	| 'code' | 'list_item' | 'definition' | 'theorem' | 'proof' | 'example';

export interface TreeContentBlock {
	block_id: string;
	role: TreeBlockRole | string;
	text: string;
	page_index: number;
	bbox: [number, number, number, number] | number[];
	order: number;
	testable: boolean;
	suggested_prompt?: string | null;
	// figure-only
	caption?: string | null;
	caption_number?: string | null;
	figure_type?: string | null;
}

export interface TreeNode {
	node_id: string;
	type: string;               // book | part | chapter | section | subsection
	level: number;
	title: string;
	number: string;
	page_start: number;
	page_end: number;
	y_start: number;
	confidence: number;
	source: string;
	excluded: boolean;
	matter: 'front' | 'body' | 'back' | string;
	content_blocks: TreeContentBlock[];
	children: TreeNode[];
}

export interface KnowledgeTree {
	book_id: number | null;
	title: string;
	parser_version: string;
	total_pages: number;
	status: 'ready' | 'parsing' | 'error' | string;
	error?: string | null;
	detection_method?: string | null;
	detection_confidence?: number | null;
	node_count: number;
	block_count: number;
	figure_count: number;
	warnings: string[];
	version?: number | null;
	updated_at?: string | null;
	gen_prefs?: DeckPrefs | null;
	root: TreeNode;
}

/** Deck-builder preferences (mirror of tb/services/tree_cut_drafter.DeckPrefs). */
export type DeckCardType = 'pretesting_region' | 'figure' | 'heading_qa';
export type DeckSubdeckLevel = 'flat' | 'chapter' | 'section' | 'full';
export type DeckFrontMode = 'heading' | 'heuristic';

export interface DeckPrefs {
	card_types: DeckCardType[];
	front_mode: DeckFrontMode;
	subdeck_level: DeckSubdeckLevel;
	deck_name?: string | null;
}

export interface DeckPlan {
	total_cards: number;
	by_type: Record<string, number>;
	subdecks: { name: string; cards: number }[];
	sample?: {
		card_type?: string;
		deck_path?: string;
		front_text?: string | null;
		back_text?: string | null;
		back_page?: number;
		back_bbox?: number[];
	} | null;
}

export interface DraftCutsResponse {
	book_id: number;
	created: number;
	replaced: number;
	plan?: DeckPlan | null;
}

/** A user-marked example heading for teach-by-example detection (assist mode). */
export interface HeadingExample {
	page: number;
	bbox: number[];          // normalized [x0,y0,x1,y1]
	level: number;           // 0=chapter .. 3=subsection
}

/** Result of opt-in AI pretesting-front generation. */
export interface AiFrontsResponse {
	generated: number;
	fronts: Record<string, string>;   // block_id -> front cue
	model?: string | null;
	cost_usd: number;
	error?: string | null;
}

/** A read-only highlight overlay for the tree viewer (fed to UniversalPreview). */
export interface TreeBlockOverlay {
	id: string;
	page_number: number;
	x: number;
	y: number;
	width: number;
	height: number;
	role: string;
	label?: string;
}

// ---------------------------------------------------------------------------
// TimeTunes
// Mirrors backend/app/modules/timetunes/schemas.py.
// ---------------------------------------------------------------------------

export interface TtTag {
	id: string;
	name: string;
	color?: string;
	created_at: string;
	updated_at?: string;
}

export interface TtProject {
	id: string;
	name: string;
	description?: string;
	color?: string;
	is_archived?: boolean;
	created_at: string;
	updated_at?: string;
}

export interface TtTimeEntry {
	id: string;
	description?: string;
	start_time: string;
	end_time?: string;
	duration?: number; // minutes
	is_running?: boolean;
	project_id?: string;
	/** Optional link into the library's content graph. */
	topic_id?: number;
	created_at: string;
	updated_at?: string;
	project?: TtProject;
	tags: TtTag[];
}

export interface TtTimeEntryInput {
	description?: string;
	start_time: string;
	end_time?: string;
	duration?: number;
	is_running?: boolean;
	project_id?: string;
	topic_id?: number;
	tag_ids?: string[];
}

export interface TtTimeSummary {
	total_entries: number;
	total_duration_minutes: number;
	average_entry_minutes?: number;
	longest_entry_minutes?: number;
	shortest_entry_minutes?: number;
	first_entry_date?: string;
	last_entry_date?: string;
}

export interface TtProjectTimeSummary {
	project_id: string;
	project_name: string;
	project_color?: string;
	total_entries: number;
	total_duration_minutes: number;
	percentage_of_total: number;
}

export interface TtTagTimeSummary {
	tag_id: string;
	tag_name: string;
	tag_color?: string;
	total_entries: number;
	total_duration_minutes: number;
	percentage_of_total: number;
}

export interface TtDailyTimeSummary {
	date: string;
	total_entries: number;
	total_duration_minutes: number;
	projects?: Record<string, number>;
}
