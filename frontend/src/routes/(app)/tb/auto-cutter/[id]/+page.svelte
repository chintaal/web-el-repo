<script lang="ts">
	/**
	 * /auto-cutter route overview
	 *
	 * This route keeps one long-lived client-side state model across three user-visible steps:
	 * 1) Playground (`step = 'headings'`) for detection setup or manual calibration
	 * 2) Cards (`step = 'cuts'`) for reviewing generated regions
	 * 3) Export (`step = 'review'`) after persistence
	 *
	 * Important invariants:
	 * - `proposedCuts` is always the source of truth for generated regions.
	 * - `acceptedIds` and `rejectedIds` are mutually exclusive sets.
	 * - Draw/resize interactions are allowed only while `proposedCuts.length === 0`.
	 * - Overlay placement relies on page-relative coordinates; absolute values are derived for save payloads.
	 */




	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { untrack } from 'svelte';
	import { on } from 'svelte/events';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import type { ChapterTreeNode, ProposedCut, SeedExample, CVCard } from '$lib/api/client';
	import { absoluteRangeToRegions } from '$lib/tb/utils/pdf-coordinates';
	import { flattenTree, buildAnchors, applyAutoAcceptPolicy, buildSavePayload, getCutSegments, getExcludedPages } from '$lib/tb/utils/auto-cutter-helpers';
	import { triggerBlobDownload, triggerURLDownload } from '$lib/utils/file-download';
	import type { PageData } from './$types';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import * as Tooltip from '$lib/components/ui/tooltip/index.js';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Download from '@lucide/svelte/icons/download';
	import Wand2 from '@lucide/svelte/icons/wand-2';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Check from '@lucide/svelte/icons/check';
	import X from '@lucide/svelte/icons/x';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Zap from '@lucide/svelte/icons/zap';
	import EyeOff from '@lucide/svelte/icons/eye-off';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import ScanEye from '@lucide/svelte/icons/scan-eye';


	let { data } = $props<{ data: PageData }>();

	let bookId = $state(data.bookId);
	let book = $state((data.book ?? { title: 'Loading...', total_pages: 0 }) as any);
	let headings = $state<ChapterTreeNode[]>(data.headings ?? []);
	let initialLoading = $state(!data.book);

	// ── Wizard step ──────────────────────────────
	// UI step only controls what panel is visible. Core state remains shared.
	let step = $state<'headings' | 'cuts' | 'review'>('headings');

	// ── Heading selection state ──────────────────
	// Used by heading-based generation and heading-based calibration flows.
	let selectedHeadingIds = $state<Set<number>>(new Set());
	let collapsedIds = $state<Set<number>>(new Set());
	let detecting = $state(false);

	// ── Cut generation state ─────────────────────
	// `proposedCuts` can come from multiple workflows (tree anchors, questions, sections, drawn examples).
	let proposedCuts = $state<ProposedCut[]>([]);
	let acceptedIds = $state<Set<string>>(new Set());
	let rejectedIds = $state<Set<string>>(new Set());
	let generating = $state(false);
	let calibrating = $state(false);
	let modelTrained = $state(false);
	let saving = $state(false);
	let exporting = $state(false);
	let selectedProposedCut = $state<ProposedCut | null>(null);
	let showExcluded = $state(false);
	let cardCount = $state(0);

	// ── Draw-on-PDF calibration (Ankify-style) ──
	// We keep absolute Y ranges for interactive editing, then split them into page-local regions for the API.
	interface CalibrationGroup {
		id: number;
		absStart: number;
		absEnd: number;
		label: SeedExample['label'];
		pageRegions: SeedExample[];
	}
	let calibrationGroups = $state<CalibrationGroup[]>([]);
	let _nextGroupId = 0;
	// Flat region list expected by learnFromExamples API.
	let calibrationRegions = $derived(calibrationGroups.flatMap(g => g.pageRegions));
	let drawMode = $state<'heading' | 'content' | null>(null);
	let selectionStartY = $state<number | null>(null);
	let currentMouseY = $state<number | null>(null);
	let isSelecting = $state(false);
	let selectedRegionIndex = $state<number | null>(null);
	let resizingRegionIndex = $state<number | null>(null);
	let resizeEdge = $state<'top' | 'bottom' | null>(null);
	let resizeStartY = $state<number>(0);
	let cursorX = $state<number | null>(null);
	let cursorY = $state<number | null>(null);
	let cursorClientX = $state<number | null>(null);
	let cursorClientY = $state<number | null>(null);

	// ── PDF continuous scroll state ──────────────
	// The page-heights array drives all coordinate conversions; keep it in sync with loaded image heights.
	let scrollContainer = $state<HTMLDivElement | null>(null);
	let pdfContentRef = $state<HTMLDivElement | null>(null);
	// Initialize all page heights to the placeholder height (1200px) so that
	// toAbsoluteY() can give reasonable positions even for unloaded pages.
	const PLACEHOLDER_HEIGHT = 1200;
	let pageHeights = $state<number[]>(
		Array.from({ length: data.book?.total_pages ?? 0 }, () => PLACEHOLDER_HEIGHT)
	);
	let pagesToLoad = $state<Set<number>>(new Set([0, 1, 2, 3, 4]));
	let loadedPages = $state<Set<number>>(new Set());

	onMount(async () => {
		if (!data.book) {
			try {
				const [hydratedBook, headingsResponse] = await Promise.all([
					apiClient.getBook(bookId),
					apiClient.suggestHeadings(bookId).catch(() => ({ book_id: bookId, headings: [] }))
				]);
				book = hydratedBook as any;
				headings = headingsResponse.headings ?? [];
			} catch (e: unknown) {
				toast.error(e instanceof Error ? e.message : 'Failed to load book');
			} finally {
				initialLoading = false;
			}
		}
	});

	$effect(() => {
		if ((book?.total_pages ?? 0) > 0 && pageHeights.length !== book.total_pages) {
			pageHeights = Array.from({ length: book.total_pages }, () => PLACEHOLDER_HEIGHT);
		}
	});

	let pageImages = $derived.by(() => {
		// Derived to react to `bookId` and `book` updates in a single place.
		if (!book) return [];
		return Array.from({ length: book.total_pages }, (_, i) => ({
			number: i + 1,
			imageUrl: apiClient.getPageImageURL(bookId, i + 1),
		}));
	});

	// ── Derived counts ───────────────────────────
	// Keep these derived values cheap; they are used heavily by template rendering.
	let totalFlat = $derived(flattenTree(headings).length);

	// Excluded page set — pages belonging to excluded chapters
	let excludedPageSet = $derived(getExcludedPages(headings));
	let excludedChapterCount = $derived(flattenTree(headings).filter(h => h.excluded).length);

	let frontCuts = $derived(proposedCuts.filter(c => c.section_type === 'front'));
	let backCuts = $derived(proposedCuts.filter(c => c.section_type === 'back'));
	let excludedCuts = $derived(proposedCuts.filter(c => c.section_type === 'exclude'));
	let acceptedCuts = $derived(proposedCuts.filter(c => acceptedIds.has(c.temp_id)));
	let visibleCuts = $derived(
		proposedCuts.filter(c => {
			if (rejectedIds.has(c.temp_id)) return false;
			if (c.section_type === 'exclude' && !showExcluded) return false;
			return true;
		})
	);
	let acceptedCardCount = $derived(() => {
		const cardIndices = new Set<number>();
		for (const c of acceptedCuts) {
			if (c.card_index >= 0) cardIndices.add(c.card_index);
		}
		return cardIndices.size;
	});
	interface HeadingGroup {
		cardIndex: number;
		heading: ProposedCut | null;
		cuts: ProposedCut[];
		allCuts: ProposedCut[];
		startPage: number;
		endPage: number;
		actionableCount: number;
		acceptedCount: number;
	}
	let headingGroups = $derived.by(() => {
		const grouped = new Map<number, ProposedCut[]>();
		for (const cut of proposedCuts) {
			const key = cut.card_index >= 0 ? cut.card_index : cut.section_order;
			const list = grouped.get(key) ?? [];
			list.push(cut);
			grouped.set(key, list);
		}

		return Array.from(grouped.entries())
			.map(([cardIndex, cuts]) => {
				const ordered = cuts
					.slice()
					.sort((a, b) => a.section_order - b.section_order || a.page_number - b.page_number || a.y - b.y);
				const heading = ordered.find(c => c.section_type === 'front') ?? null;
				const childCuts = ordered.filter(c => c.section_type !== 'front');
				const actionable = ordered.filter(c => c.section_type !== 'exclude');
				return {
					cardIndex,
					heading,
					cuts: childCuts,
					allCuts: ordered,
					startPage: heading?.page_number ?? ordered[0]?.page_number ?? 0,
					endPage: ordered.reduce((max, cut) => Math.max(max, cut.end_page ?? cut.page_number), 0),
					actionableCount: actionable.length,
					acceptedCount: actionable.filter(c => acceptedIds.has(c.temp_id)).length,
				};
			})
			.sort((a, b) => {
				const aOrder = a.heading?.section_order ?? a.allCuts[0]?.section_order ?? 0;
				const bOrder = b.heading?.section_order ?? b.allCuts[0]?.section_order ?? 0;
				return aOrder - bOrder;
			});
	});

	// ── Per-page cut segments for percentage-based positioning ──
	// See getCutSegments() in auto-cutter-helpers.ts.

	// ── Helpers ──────────────────────────────────

	function toggleHeading(id: number) {
		const next = new Set(selectedHeadingIds);
		if (next.has(id)) next.delete(id); else next.add(id);
		selectedHeadingIds = next;
	}

	function toggleCollapse(id: number) {
		const next = new Set(collapsedIds);
		if (next.has(id)) next.delete(id); else next.add(id);
		collapsedIds = next;
	}

	function selectAll() {
		selectedHeadingIds = new Set(flattenTree(headings).map(h => h.id));
	}

	function selectNone() {
		selectedHeadingIds = new Set();
	}

	function selectLevel(level: number) {
		const ids = flattenTree(headings).filter(h => h.level === level).map(h => h.id);
		const next = new Set(selectedHeadingIds);
		for (const id of ids) next.add(id);
		selectedHeadingIds = next;
	}

	async function detectHeadings() {
		// Legacy detector call + normalized heading tree fetch.
		detecting = true;
		try {
			await apiClient.detectChapters(bookId, true, 'legacy');
			const resp = await apiClient.suggestHeadings(bookId);
			headings = resp.headings;
			selectAll();
			toast.success(`Detected ${flattenTree(headings).length} headings`);
		} catch (e: any) {
			toast.error(e.message || 'Detection failed');
		} finally {
			detecting = false;
		}
	}

	// ── Cut generation ───────────────────────────

	/**
	 * Shared post-generation state update. Called by all generation workflows.
	 * Applies the default acceptance policy and transitions to the cuts step.
	 */
	function applyGeneration(resp: { cuts: ProposedCut[]; card_count: number }, resetDrawing = false) {
		proposedCuts = resp.cuts;
		cardCount = resp.card_count;
		if (resetDrawing) {
			calibrationGroups = [];
			drawMode = null;
		}
		const policy = applyAutoAcceptPolicy(resp.cuts);
		acceptedIds = policy.acceptedIds;
		rejectedIds = policy.rejectedIds;
		step = 'cuts';
	}

	async function generateCuts() {
		if (selectedHeadingIds.size === 0) {
			toast.warning('Select at least one heading');
			return;
		}

		generating = true;
		try {
			const anchors = buildAnchors(headings, selectedHeadingIds);
			const resp = await apiClient.generateAutoCuts(bookId, anchors, segmentationApiOpts);
			applyGeneration(resp);
			toast.success(
				`${resp.card_count} cards formed (${resp.front_count} Q + ${resp.back_count} A), ${resp.excluded_count} excluded`
			);
		} catch (e: any) {
			toast.error(e.message || 'Generation failed');
		} finally {
			generating = false;
		}
	}

	async function calibrateAndDetect() {
		if (selectedHeadingIds.size < 2) {
			toast.warning('Select at least 2 headings to calibrate the model');
			return;
		}

		calibrating = true;
		try {
			const anchors = buildAnchors(headings, selectedHeadingIds);

			const learnResp = await apiClient.learnFromAnchors(bookId, anchors);
			if (!learnResp.success) {
				toast.error('Could not train model from selected headings');
				calibrating = false;
				return;
			}
			modelTrained = true;
			toast.success(
				`Trained from ${learnResp.examples_used} examples, found ${learnResp.headings_detected} headings across the book`
			);

			// Calibrated generation. Positional booleans are explicit to preserve mode behavior.
			const resp = await apiClient.generateAutoCuts(bookId, anchors, {
				...segmentationApiOpts,
				useLearnedModel: true,
			});
			applyGeneration(resp);
			toast.success(
				`${resp.card_count} cards formed (${resp.front_count} Q + ${resp.back_count} A), ${resp.excluded_count} excluded`
			);
		} catch (e: any) {
			toast.error(e.message || 'Calibration failed');
		} finally {
			calibrating = false;
		}
	}

	function acceptAllCards() {
		const nonExclude = proposedCuts.filter(c => c.section_type !== 'exclude');
		acceptedIds = new Set(nonExclude.map(c => c.temp_id));
		rejectedIds = new Set();
	}

	function toggleAccept(tempId: string) {
		const nextA = new Set(acceptedIds);
		const nextR = new Set(rejectedIds);
		if (nextA.has(tempId)) {
			nextA.delete(tempId);
		} else {
			nextA.add(tempId);
			nextR.delete(tempId);
		}
		acceptedIds = nextA;
		rejectedIds = nextR;
	}

	function toggleReject(tempId: string) {
		const nextA = new Set(acceptedIds);
		const nextR = new Set(rejectedIds);
		if (nextR.has(tempId)) {
			nextR.delete(tempId);
		} else {
			nextR.add(tempId);
			nextA.delete(tempId);
		}
		acceptedIds = nextA;
		rejectedIds = nextR;
	}

	// ── Ternary tape: cycle / set section type ───
	const _SECTION_CYCLE: Record<string, 'front' | 'back' | 'exclude'> = {
		front: 'back',
		back: 'exclude',
		exclude: 'front',
	};

	function cycleSectionType(tempId: string) {
		proposedCuts = proposedCuts.map(c =>
			c.temp_id === tempId ? { ...c, section_type: _SECTION_CYCLE[c.section_type] ?? 'front' } : c
		);
		if (selectedProposedCut?.temp_id === tempId) {
			selectedProposedCut = { ...selectedProposedCut, section_type: _SECTION_CYCLE[selectedProposedCut.section_type] ?? 'front' };
		}
	}

	function setSectionType(tempId: string, type: 'front' | 'back' | 'exclude') {
		proposedCuts = proposedCuts.map(c =>
			c.temp_id === tempId ? { ...c, section_type: type } : c
		);
		if (selectedProposedCut?.temp_id === tempId) {
			selectedProposedCut = { ...selectedProposedCut, section_type: type };
		}
	}

	function toggleCardAccept(ci: number) {
		// Card-level toggle updates all non-excluded cuts sharing the same card index.
		const cardCuts = proposedCuts.filter(c => c.card_index === ci && c.section_type !== 'exclude');
		const allAccepted = cardCuts.every(c => acceptedIds.has(c.temp_id));
		const nextA = new Set(acceptedIds);
		const nextR = new Set(rejectedIds);
		for (const c of cardCuts) {
			if (allAccepted) {
				nextA.delete(c.temp_id);
			} else {
				nextA.add(c.temp_id);
				nextR.delete(c.temp_id);
			}
		}
		acceptedIds = nextA;
		rejectedIds = nextR;
	}

	// ── PDF page loading ─────────────────────────

	$effect(() => {
		// Observer lifecycle is tied to visible playground steps to avoid unnecessary observers in review mode.
		if (!scrollContainer || (step !== 'headings' && step !== 'cuts')) return;

		const observer = new IntersectionObserver(
			(entries) => {
				untrack(() => {
					entries.forEach(entry => {
						if (entry.isIntersecting) {
							const pageNum = parseInt((entry.target as HTMLElement).dataset.page || '0');
							const index = pageNum - 1;
							if (index >= 0 && index < pageImages.length) {
								pagesToLoad.add(index);
								pagesToLoad = new Set(pagesToLoad);
							}
						}
					});
				});
			},
			{ root: null, rootMargin: '500px', threshold: 0 }
		);

		untrack(() => {
			if (scrollContainer) {
				const elements = scrollContainer.querySelectorAll('[data-page]');
				elements.forEach(el => observer.observe(el));
			}
		});

		return () => observer.disconnect();
	});

	function onImageLoad(pageNumber: number, img: HTMLImageElement) {
		// Update measured height as soon as image resolves; subsequent Y transforms depend on this.
		const index = pageNumber - 1;
		pageHeights[index] = img.getBoundingClientRect().height;
		loadedPages.add(index);
		loadedPages = new Set(loadedPages);
	}

	// ── Draw selection (Ankify-style on PDF) ─────
	/** Y position in PDF content coordinate system (0 = top of first page). Use content div ref so cut aligns with cursor. */
	function getAbsoluteYFromEvent(event: MouseEvent): number | null {
		if (!pdfContentRef) return null;
		const rect = pdfContentRef.getBoundingClientRect();
		return event.clientY - rect.top;
	}

	function handleDrawMouseDown(event: MouseEvent) {
		// Drawing and editing are mutually exclusive with generated overlays to prevent conflicting interactions.
		if (!scrollContainer || proposedCuts.length > 0) return;
		const target = event.target as HTMLElement;
		if (target.closest('button') || target.closest('[data-resize-handle]')) return;
		if (target.closest('[data-cut-overlay]')) {
			// Click on a region: select it (don't start draw)
			return;
		}
		if (!drawMode) return;
		const absoluteY = getAbsoluteYFromEvent(event);
		if (absoluteY == null) return;
		selectionStartY = absoluteY;
		currentMouseY = absoluteY;
		isSelecting = true;
	}

	function handleDrawMouseMove(event: MouseEvent) {
		if (!scrollContainer) return;
		cursorClientX = event.clientX;
		cursorClientY = event.clientY;
		const absoluteY = getAbsoluteYFromEvent(event);

		// Cursor rendering and drag state updates only make sense in no-cuts mode.
		const inPlaygroundNoCuts = (step === 'headings' || step === 'cuts') && proposedCuts.length === 0;
		if (!inPlaygroundNoCuts) return;

		if (absoluteY == null) return;

		if (resizingRegionIndex !== null && resizeEdge !== null) {
			const delta = absoluteY - resizeStartY;
			const group = calibrationGroups[resizingRegionIndex];
			if (!group) return;
			const totalContentH = pageHeights.reduce((a, b) => a + b, 0);
			const minH = 20;
			let newAbsStart: number, newAbsEnd: number;
			if (resizeEdge === 'top') {
				newAbsStart = Math.max(0, group.absStart + delta);
				newAbsEnd = group.absEnd;
			} else {
				newAbsStart = group.absStart;
				newAbsEnd = Math.min(totalContentH, Math.max(group.absStart + minH, group.absEnd + delta));
			}
			if (newAbsEnd - newAbsStart < minH) return;
			calibrationGroups = calibrationGroups.map((g, i) =>
				i === resizingRegionIndex
					? { ...g, absStart: newAbsStart, absEnd: newAbsEnd, pageRegions: absoluteRangeToRegions(pageHeights, newAbsStart, newAbsEnd, g.label) }
					: g
			);
			selectedRegionIndex = resizingRegionIndex;
			resizeStartY = absoluteY;
			return;
		}

		if (isSelecting) {
			currentMouseY = absoluteY;
		}
		if (pdfContentRef) {
			const rect = pdfContentRef.getBoundingClientRect();
			cursorX = event.clientX - rect.left;
			cursorY = event.clientY - rect.top;
		}
	}

	function handleDrawMouseUp() {
		if (resizingRegionIndex !== null) {
			resizingRegionIndex = null;
			resizeEdge = null;
			return;
		}
		if (!scrollContainer || !isSelecting || selectionStartY === null || currentMouseY === null || !drawMode) return;
		// Only finish draw when in playground with no cuts
		if (proposedCuts.length > 0) return;
		const startY = Math.min(selectionStartY, currentMouseY);
		const endY = Math.max(selectionStartY, currentMouseY);
		const height = endY - startY;
		if (height < 20) {
			selectionStartY = null;
			currentMouseY = null;
			isSelecting = false;
			return;
		}
		// Map UI labels (Question/Answer) to model labels (heading/content).
		const label = drawMode === 'heading' ? 'heading' : 'content';
		const pageRegions = absoluteRangeToRegions(pageHeights, startY, endY, label);
		calibrationGroups = [...calibrationGroups, { id: _nextGroupId++, absStart: startY, absEnd: endY, label, pageRegions }];
		selectionStartY = null;
		currentMouseY = null;
		isSelecting = false;
	}

	function handleDrawMouseLeave() {
		cursorX = null;
		cursorY = null;
		cursorClientX = null;
		cursorClientY = null;
	}

	function startResizeCalibration(index: number, edge: 'top' | 'bottom', event: MouseEvent) {
		event.stopPropagation();
		event.preventDefault();
		if (!scrollContainer) return;
		const absoluteY = getAbsoluteYFromEvent(event);
		if (absoluteY == null) return;
		resizingRegionIndex = index;
		resizeEdge = edge;
		resizeStartY = absoluteY;
	}

	function removeCalibrationRegion(index: number) {
		calibrationGroups = calibrationGroups.filter((_, i) => i !== index);
		if (selectedRegionIndex === index) selectedRegionIndex = null;
		else if (selectedRegionIndex !== null && selectedRegionIndex > index) selectedRegionIndex = selectedRegionIndex - 1;
	}

	function selectCalibrationRegion(index: number) {
		selectedRegionIndex = selectedRegionIndex === index ? null : index;
	}

	function clearCalibrationRegions() {
		calibrationGroups = [];
	}

	const headingRegionCount = $derived(calibrationGroups.filter(g => g.label === 'heading').length);

	async function calibrateFromDrawnSelection() {
		if (headingRegionCount < 2) {
			toast.warning('Draw at least 2 question/heading regions on the PDF to calibrate');
			return;
		}
		calibrating = true;
		try {
			const learnResp = await apiClient.learnFromExamples(bookId, calibrationRegions);
			if (!learnResp.success) {
				toast.error('Could not train model from your selection');
				calibrating = false;
				return;
			}
			toast.success(`Trained from ${learnResp.examples_used} examples, found ${learnResp.headings_detected} headings`);
			// Empty anchors means detection starts from learned visual examples only.
			const resp = await apiClient.generateAutoCuts(bookId, [], {
				...segmentationApiOpts,
				useLearnedModel: true,
			});
			applyGeneration(resp, true);
			toast.success(`${resp.card_count} cards (${resp.front_count} Q + ${resp.back_count} A)`);
		} catch (e: any) {
			toast.error(e.message || 'Calibration failed');
		} finally {
			calibrating = false;
		}
	}

	async function detectQuestions() {
		calibrating = true;
		try {
			const resp = await apiClient.generateAutoCuts(bookId, [], {
				useQuestionDetection: true,
				useTwoStageCuts: false,
				useReliablePipeline: false,
			});
			applyGeneration(resp, true);
			if (resp.card_count === 0) {
				toast.warning('No questions detected in this PDF. Try auto-detect sections instead.');
			} else {
				toast.success(`${resp.card_count} Q&A cards detected (${resp.front_count} Q + ${resp.back_count} A)`);
			}
		} catch (e: any) {
			toast.error(e.message || 'Question detection failed');
		} finally {
			calibrating = false;
		}
	}

	async function autoDetectSections() {
		calibrating = true;
		try {
			// Section detector mode, independent from drawn calibration examples.
			const resp = await apiClient.generateAutoCuts(bookId, [], {
				...segmentationApiOpts,
				useAutoSegment: true,
			});
			applyGeneration(resp, true);
			if (resp.card_count === 0) {
				toast.warning('No sections detected. Try the calibration approach or question detection.');
			} else {
				toast.success(`${resp.card_count} section cards (${resp.front_count} headings + ${resp.back_count} content blocks)`);
			}
		} catch (e: any) {
			toast.error(e.message || 'Auto-detect failed');
		} finally {
			calibrating = false;
		}
	}

	// ── CV Auto Cards Maker ─────────────────────
	// Vision-first heading detection — separate engine from the standard auto-cutter.
	let cvMinConfidence = $state(0.50);

	/** When true, POST /generate uses the pre-reliable AutoCutter path (no chapter spine, no partition pass). */
	let useLegacyCutter = $state(false);

	const segmentationApiOpts = $derived({
		useTwoStageCuts: true,
		useReliablePipeline: !useLegacyCutter,
	});

	function cvCardsToProposedCuts(cards: CVCard[]): ProposedCut[] {
		const cuts: ProposedCut[] = [];
		for (const card of cards) {
			// Front cut (heading)
			cuts.push({
				temp_id: card.temp_id,
				page_number: card.heading_page,
				x: 0,
				y: card.heading_y_start,
				width: 1,
				height: card.heading_y_end - card.heading_y_start,
				absolute_y: 0,
				absolute_height: 0,
				section_type: 'front',
				section_order: card.section_order,
				content_type: 'heading',
				suitability_score: card.heading_confidence,
				suitability_label: card.suitability_label as ProposedCut['suitability_label'],
				heading_path: card.heading_path,
				card_index: card.card_index,
				keywords: [],
				text_preview: card.heading_text,
				heading_confidence: card.heading_confidence,
				heading_detection_source: card.heading_detection_source,
			});
			// Back cut (content span)
			cuts.push({
				temp_id: `${card.temp_id}_back`,
				page_number: card.content_start_page,
				x: 0,
				y: card.content_start_y,
				width: 1,
				height: card.content_end_page === card.content_start_page
					? card.content_end_y - card.content_start_y
					: 1.0 - card.content_start_y,
				absolute_y: 0,
				absolute_height: 0,
				section_type: 'back',
				section_order: card.section_order + 1,
				content_type: 'paragraph',
				suitability_score: card.suitability_score,
				suitability_label: 'recommended',
				heading_path: card.heading_path,
				card_index: card.card_index,
				keywords: [],
				text_preview: card.content_preview,
				end_page: card.content_end_page !== card.content_start_page ? card.content_end_page : undefined,
				end_y: card.content_end_page !== card.content_start_page ? card.content_end_y : undefined,
			});
		}
		return cuts;
	}

	async function cvAutoCardsGenerate() {
		calibrating = true;
		try {
			const resp = await apiClient.cvGenerateCards(
				bookId, 1, undefined, false, true, true, cvMinConfidence
			);
			const cuts = cvCardsToProposedCuts(resp.cards);
			applyGeneration({ cuts, card_count: resp.total_cards }, true);
			if (resp.total_cards === 0) {
				toast.warning('CV engine found no headings. Try lowering the sensitivity threshold.');
			} else {
				const levels = Object.entries(resp.level_counts).map(([l, c]) => `L${l}:${c}`).join(' ');
				toast.success(`CV engine: ${resp.total_cards} cards from ${resp.headings_detected} headings (${levels})`);
			}
		} catch (e: any) {
			toast.error(e.message || 'CV Auto Cards failed');
		} finally {
			calibrating = false;
		}
	}

	// ── Keyboard (Ankify-style) ─────────────────
	$effect(() => {
		// Keyboard shortcuts are active only in drawing mode to avoid interfering with cut-review interactions.
		const off = on(document, 'keydown', (e: KeyboardEvent) => {
			if ((e.target as HTMLElement)?.tagName === 'INPUT' || (e.target as HTMLElement)?.tagName === 'TEXTAREA') return;
			if (proposedCuts.length > 0) return;
			if (e.key === 'Escape') {
				selectedRegionIndex = null;
				drawMode = null;
			}
			if (selectedRegionIndex !== null && (e.key === 'Delete' || e.key === 'Backspace')) {
				e.preventDefault();
				removeCalibrationRegion(selectedRegionIndex);
				selectedRegionIndex = null;
			}
		});
		return off;
	});

	// ── Keyboard shortcuts for cut-review step ──
	$effect(() => {
		const off = on(document, 'keydown', (e: KeyboardEvent) => {
			if ((e.target as HTMLElement)?.tagName === 'INPUT' || (e.target as HTMLElement)?.tagName === 'TEXTAREA') return;
			if (!selectedProposedCut || proposedCuts.length === 0) return;
			if (e.key === 'q' || e.key === 'Q') { e.preventDefault(); setSectionType(selectedProposedCut.temp_id, 'front'); }
			if (e.key === 'a' || e.key === 'A') { e.preventDefault(); setSectionType(selectedProposedCut.temp_id, 'back'); }
			if (e.key === 'e' || e.key === 'E') { e.preventDefault(); setSectionType(selectedProposedCut.temp_id, 'exclude'); }
			if (e.key === 'Escape') { selectedProposedCut = null; }
		});
		return off;
	});

	// ── Save & export ────────────────────────────

	async function saveCuts() {
		saving = true;
		try {
			const cutItems = buildSavePayload(proposedCuts, acceptedIds);
			if (cutItems.length === 0) {
				toast.warning('No cuts accepted');
				return;
			}
			const resp = await apiClient.acceptAutoCuts(bookId, cutItems);
			toast.success(`Saved ${resp.cuts_created} cuts`);
			step = 'review';
		} catch (e: any) {
			toast.error(e.message || 'Failed to save cuts');
		} finally {
			saving = false;
		}
	}

	async function exportDeck() {
		if (exporting) return;
		exporting = true;
		const filename = `${book.title}.apkg`;
		let objectURL: string | null = null;
		try {
			const { blob } = await apiClient.generateDeck(bookId, `${book.title} - Anki Deck`);
			objectURL = triggerBlobDownload(blob, filename);
			toast.success('Deck download started');
		} catch (primaryErr) {
			try {
				const fallbackURL = apiClient.getDeckDownloadURL(bookId, `${book.title} - Anki Deck`);
				triggerURLDownload(fallbackURL, filename);
				toast.success('Deck download started (fallback)');
			} catch (e: any) {
				toast.error(e.message || 'Export failed');
			}
		} finally {
			if (objectURL) {
				window.setTimeout(() => URL.revokeObjectURL(objectURL!), 10_000);
			}
			// Delay reset briefly so rapid repeated clicks do not trigger duplicate downloads.
			window.setTimeout(() => {
				exporting = false;
			}, 800);
		}
	}

	// ── Cut overlay helpers ──────────────────────

	const SECTION_COLORS: Record<string, string> = {
		front: 'bg-success/20 border-success/60',
		back: 'bg-primary/15 border-primary/50',
		exclude: 'bg-muted/10 border-border/30 opacity-50',
	};

	const SECTION_LABELS: Record<string, string> = {
		front: 'Q',
		back: 'A',
		exclude: 'Excluded',
	};

	const LABEL_COLORS: Record<string, string> = {
		recommended: 'bg-success/10 text-success border-success/20',
		too_large: 'bg-warning/10 text-warning border-warning/20',
		split_further: 'bg-info/10 text-info border-info/20',
		excluded: 'bg-muted text-muted-foreground border-border',
	};

	function getCutColor(cut: ProposedCut): string {
		// Visual priority: explicit rejection > accepted state color > neutral preview state.
		if (rejectedIds.has(cut.temp_id)) return 'bg-destructive/10 border-destructive/30 opacity-40';
		if (acceptedIds.has(cut.temp_id)) return SECTION_COLORS[cut.section_type] || SECTION_COLORS.back;
		return 'bg-muted/30 border-muted-foreground/20';
	}

	function getSectionBadge(cut: ProposedCut): string {
		if (cut.section_type === 'front') return 'bg-success text-success-foreground';
		if (cut.section_type === 'back') return 'bg-primary text-primary-foreground';
		return 'bg-muted text-muted-foreground';
	}

	function getCutSemanticType(cut: ProposedCut): string {
		return (cut.semantic_type || cut.content_type || 'content').replace(/_/g, ' ');
	}

	function getPageRangeLabel(cut: ProposedCut): string {
		if (cut.end_page != null && cut.end_page > cut.page_number) {
			return `pp. ${cut.page_number}-${cut.end_page}`;
		}
		return `p. ${cut.page_number}`;
	}

	function getCutPreview(cut: ProposedCut): string {
		return cut.text_preview || cut.back_text || cut.front_text || 'No preview available';
	}

	// Level metadata is display-only and can be adjusted without backend schema changes.
	const LEVEL_LABELS: Record<number, string> = { 0: 'Chapter', 1: 'Section', 2: 'Subsection', 3: 'Topic' };
	const LEVEL_COLORS: Record<number, string> = {
		0: 'text-primary bg-primary/10 border-primary/20',
		1: 'text-info bg-info/10 border-info/20',
		2: 'text-info/70 bg-info/5 border-info/10',
		3: 'text-muted-foreground bg-muted border-border',
	};
</script>

<svelte:head>
	<title>Textbook Tools Auto Cutter — {book.title}</title>
</svelte:head>

<svelte:window
	onmousemove={handleDrawMouseMove}
	onmouseup={handleDrawMouseUp}
/>

{#if book}
	<header class="fixed left-0 right-0 top-0 z-50 border-b bg-background/95 backdrop-blur supports-backdrop-filter:bg-background/60">
		<div class="mx-auto flex max-w-7xl items-center justify-between px-8 py-4">
			<div class="flex items-center gap-4">
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="ghost" size="sm" class="gap-2" onclick={() => goto(`/tb/books/${bookId}`)}>
							<ArrowLeft class="size-5" />
							Back
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Back to book</Tooltip.Content>
				</Tooltip.Root>
				<div class="h-8 w-px bg-border"></div>
				<div>
					<h1 class="text-lg font-bold tracking-tight">Auto Cutter</h1>
					<p class="text-muted-foreground text-sm">{book.title} &middot; {book.total_pages} pages</p>
				</div>
			</div>

			<!-- Step indicator -->
			<div class="flex items-center gap-2">
				<button
					class="flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm transition {step === 'headings' ? 'bg-primary text-primary-foreground font-bold' : 'text-muted-foreground hover:text-foreground'}"
					onclick={() => step = 'headings'}
				>
					<span class="flex size-5 items-center justify-center rounded-full text-xs {step === 'headings' ? 'bg-primary-foreground text-primary' : 'bg-muted text-muted-foreground'}">1</span>
					Playground
				</button>
				<ChevronRight class="size-4 text-muted-foreground" />
				<button
					class="flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm transition {step === 'cuts' ? 'bg-primary text-primary-foreground font-bold' : 'text-muted-foreground hover:text-foreground'}"
					onclick={() => { if (proposedCuts.length > 0) step = 'cuts'; }}
					disabled={proposedCuts.length === 0}
				>
					<span class="flex size-5 items-center justify-center rounded-full text-xs {step === 'cuts' ? 'bg-primary-foreground text-primary' : 'bg-muted text-muted-foreground'}">2</span>
					Cards
				</button>
				<ChevronRight class="size-4 text-muted-foreground" />
				<button
					class="flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm transition {step === 'review' ? 'bg-primary text-primary-foreground font-bold' : 'text-muted-foreground hover:text-foreground'}"
					onclick={() => { if (step === 'review' || acceptedIds.size > 0) step = 'review'; }}
					disabled={step !== 'review' && acceptedIds.size === 0}
				>
					<span class="flex size-5 items-center justify-center rounded-full text-xs {step === 'review' ? 'bg-primary-foreground text-primary' : 'bg-muted text-muted-foreground'}">3</span>
					Export
				</button>
			</div>
		</div>
	</header>

	<div class="pt-20 min-h-screen bg-muted/30">
		<!--
			Playground and card-review share the same two-pane layout intentionally.
			Keeping the PDF surface stable preserves visual context while users move from setup to validation.
		-->
		{#if step === 'headings' || step === 'cuts'}
			<div class="flex h-[calc(100vh-5rem)]">
				<!-- PDF viewer: always visible; overlays when cuts exist -->
				<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
				<div
					bind:this={scrollContainer}
					class="flex-1 overflow-y-auto relative {proposedCuts.length === 0 && drawMode ? 'cursor-crosshair' : ''}"
					role="application"
					aria-label="PDF playground: draw questions and answers on the book, then run CV detection"
					onmousedown={handleDrawMouseDown}
					onmousemove={handleDrawMouseMove}
					onmouseup={handleDrawMouseUp}
					onmouseleave={() => { handleDrawMouseLeave(); if (isSelecting) handleDrawMouseUp(); }}
				>
					<div class="max-w-4xl mx-auto py-8">
						<!-- Toolbar: show when we have cuts -->
						{#if proposedCuts.length > 0}
							<div class="mb-4 flex items-center gap-3 flex-wrap px-2">
								<Badge variant="outline" class="text-sm px-3 py-1 bg-success/10 text-success border-success/20">{frontCuts.length} Q</Badge>
								<Badge variant="outline" class="text-sm px-3 py-1 bg-primary/10 text-primary border-primary/20">{backCuts.length} A</Badge>
								{#if excludedCuts.length > 0}
									<button
										class="text-sm px-3 py-1 rounded-full border transition {showExcluded ? 'bg-muted text-foreground border-border' : 'bg-muted/50 text-muted-foreground border-transparent'}"
										onclick={() => showExcluded = !showExcluded}
									>
										<EyeOff class="size-3.5 inline mr-1" />{excludedCuts.length} excluded
									</button>
								{/if}
								<Badge variant="outline" class="text-sm px-3 py-1 text-success border-success/20">{acceptedIds.size} accepted</Badge>
								<div class="flex-1"></div>
								<Button variant="outline" size="sm" onclick={acceptAllCards}>Accept All Cards</Button>
								<Button onclick={saveCuts} disabled={saving || acceptedIds.size === 0} class="gap-2">
									{#if saving}
										<Loader2 class="size-4 animate-spin" />
										Saving...
									{:else}
										<Check class="size-4" />
										Save {acceptedIds.size} Cuts
									{/if}
								</Button>
							</div>
						{:else}
							<!-- When no cuts: draw on the PDF (Ankify-style) -->
							<div class="mb-4 px-2 flex items-center gap-2 text-muted-foreground text-sm">
								<Sparkles class="size-4" />
								In the sidebar choose <strong>Question</strong> or <strong>Answer</strong>, then drag on the PDF to mark regions. Click “Calibrate from my selection” to run the ML/CV workflow.
							</div>
						{/if}

						<div bind:this={pdfContentRef} class="relative rounded-lg border bg-card shadow-lg overflow-hidden flex flex-col">
							<!-- Calibration regions (drawn on PDF) and selection-in-progress -->
							{#if proposedCuts.length === 0}
								<!-- Crosshair when draw mode is on: fixed to viewport so it sits exactly on the cursor -->
								{#if drawMode && cursorClientX !== null && cursorClientY !== null}
									<div class="fixed inset-0 pointer-events-none z-100" style="left: 0; top: 0; right: 0; bottom: 0;">
										<div class="absolute bg-primary/60" style="left: {cursorClientX}px; top: 0; width: 2px; height: 100vh; transform: translateX(-1px);"></div>
										<div class="absolute bg-primary/60" style="left: 0; top: {cursorClientY}px; width: 100vw; height: 2px; transform: translateY(-1px);"></div>
									</div>
								{/if}
								{#each calibrationGroups as group, idx (group.id)}
									{@const absH = group.absEnd - group.absStart}
									{#if absH > 0}
										<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
										<div
											data-cut-overlay
											class="absolute left-0 right-0 border-2 pointer-events-auto z-5 group/cal group/cut transition-all {group.label === 'heading' ? 'bg-success/25 border-success/60' : 'bg-primary/20 border-primary/50'} {selectedRegionIndex === idx ? 'ring-4 ring-offset-2 ring-primary z-10' : ''}"
											style="top: {group.absStart}px; height: {absH}px;"
											onclick={(e) => { e.stopPropagation(); selectCalibrationRegion(idx); }}
											onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectCalibrationRegion(idx); } }}
											role="button"
											tabindex="0"
										>
											<span class="absolute left-2 top-1 text-[10px] font-bold px-1.5 py-0.5 rounded pointer-events-none {group.label === 'heading' ? 'bg-success text-success-foreground' : 'bg-primary text-primary-foreground'}">
												{group.label === 'heading' ? 'Q' : 'A'}
											</span>
											<button
												type="button"
												class="absolute right-2 top-1 size-5 rounded-full bg-destructive hover:bg-destructive/90 text-white flex items-center justify-center text-xs opacity-0 group-hover/cal:opacity-100 transition-opacity"
												onclick={(e) => { e.stopPropagation(); removeCalibrationRegion(idx); }}
												aria-label="Remove region"
											>×</button>
											<!-- Resize handles (Ankify-style) -->
											<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
											<div
												data-resize-handle
												class="absolute left-0 right-0 h-2 -top-1 cursor-ns-resize hover:bg-primary/50 opacity-0 group-hover/cal:opacity-100 transition-opacity z-6"
												onmousedown={(e) => startResizeCalibration(idx, 'top', e)}
												role="separator"
												aria-label="Resize from top"
											></div>
											<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
											<div
												data-resize-handle
												class="absolute left-0 right-0 h-2 -bottom-1 cursor-ns-resize hover:bg-primary/50 opacity-0 group-hover/cal:opacity-100 transition-opacity z-6"
												onmousedown={(e) => startResizeCalibration(idx, 'bottom', e)}
												role="separator"
												aria-label="Resize from bottom"
											></div>
										</div>
									{/if}
								{/each}
								{#if isSelecting && selectionStartY !== null && currentMouseY !== null}
									{@const drawStart = Math.min(selectionStartY, currentMouseY)}
									{@const drawH = Math.abs(currentMouseY - selectionStartY)}
									<div
										class="absolute left-0 right-0 border-2 border-dashed border-primary bg-primary/10 z-6"
										style="top: {drawStart}px; height: {drawH}px;"
									>
										<span class="absolute left-2 top-1 text-[10px] font-bold px-1.5 py-0.5 rounded bg-primary text-primary-foreground">
											{drawMode === 'heading' ? 'Q' : 'A'}
										</span>
									</div>
								{/if}
							{/if}
							{#each pageImages as page, index (page.number)}
								<div class="relative w-full shrink-0" style="margin: 0;" data-page={page.number}>
									{#if pagesToLoad.has(index)}
										<img
											src={page.imageUrl}
											alt="Page {page.number}"
											class="w-full block align-top"
											style="display: block; margin: 0; vertical-align: top;"
											draggable="false"
											onload={(e) => onImageLoad(page.number, e.currentTarget as HTMLImageElement)}
										/>
									{:else}
										<div
											class="w-full bg-muted flex items-center justify-center text-muted-foreground"
											style="height: {PLACEHOLDER_HEIGHT}px; margin: 0;"
										>
											Page {page.number}
										</div>
									{/if}

									<!-- Excluded page overlay -->
									{#if excludedPageSet.has(page.number)}
										<div
											class="pointer-events-none absolute inset-0 z-[5] flex items-center justify-center bg-muted/40"
										>
											<div class="flex items-center gap-1.5 rounded-full border border-destructive/20 bg-background/90 px-3 py-1.5 shadow-sm">
												<EyeOff class="h-3.5 w-3.5 text-destructive/60" />
												<span class="text-xs font-medium text-destructive/70">Excluded</span>
											</div>
										</div>
									{/if}

									<!-- Per-page cut overlays (percentage-positioned, always accurate) -->
									{#each getCutSegments(visibleCuts, page.number) as seg (seg.cut.temp_id + '_p' + page.number)}
										{@const cut = seg.cut}
										{@const isAccepted = acceptedIds.has(cut.temp_id)}
										{@const isRejected = rejectedIds.has(cut.temp_id)}
										{@const isSelected = selectedProposedCut?.temp_id === cut.temp_id}

										<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
										<div
											class="absolute left-0 right-0 border-y-2 transition-all duration-200 group/cut {getCutColor(cut)} {isSelected ? 'ring-2 ring-primary z-10' : ''}"
											style="top: {seg.yStart * 100}%; height: {(seg.yEnd - seg.yStart) * 100}%;"
											onclick={() => selectedProposedCut = isSelected ? null : cut}
											onkeydown={(e) => e.key === 'Enter' && (selectedProposedCut = isSelected ? null : cut)}
											role="button"
											tabindex="0"
										>
											{#if seg.isFirst}
											<!-- Section type badge (Q / A / Excluded) — click to cycle ternary tape -->
											<div class="absolute left-2 top-2 flex items-center gap-1.5">
												<button
													type="button"
													class="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded shadow-sm hover:opacity-75 transition-opacity {getSectionBadge(cut)}"
													onclick={(e) => { e.stopPropagation(); cycleSectionType(cut.temp_id); }}
													title="Click to cycle: Q → A → Excluded"
												>
													{SECTION_LABELS[cut.section_type]}
												</button>
												{#if cut.section_type !== 'exclude' && cut.card_index >= 0}
													<span class="text-[10px] font-mono bg-card/80 px-1.5 py-0.5 rounded pointer-events-none">#{cut.card_index + 1}</span>
												{/if}
												{#if cut.section_type === 'back'}
													<span class="text-[10px] font-medium px-1.5 py-0.5 rounded border pointer-events-none {LABEL_COLORS[cut.suitability_label] || ''}">
														{cut.suitability_label === 'recommended' ? 'Rec' : cut.suitability_label === 'too_large' ? 'Large' : cut.suitability_label === 'excluded' ? 'Excl' : 'Split?'}
													</span>
												{/if}
												{#if cut.section_type === 'back' && cut.content_type !== 'paragraph'}
													<span class="text-[10px] bg-card/80 px-1.5 py-0.5 rounded capitalize pointer-events-none">{cut.content_type}</span>
												{/if}
											</div>

											<!-- Heading path -->
											{#if cut.heading_path && cut.section_type === 'front'}
												<div class="absolute right-2 top-2 text-[10px] text-muted-foreground bg-card/80 px-1.5 py-0.5 rounded max-w-56 truncate pointer-events-none">
													{cut.heading_path}
												</div>
											{/if}

											<!-- Accept/reject buttons -->
											{#if cut.section_type !== 'exclude'}
												<div class="absolute right-2 bottom-2 flex items-center gap-1 opacity-0 group-hover/cut:opacity-100 transition-opacity">
													<button
														class="size-7 rounded-full flex items-center justify-center transition {isAccepted ? 'bg-success text-white' : 'bg-card/90 hover:bg-success/20 text-success'}"
														onclick={(e) => { e.stopPropagation(); toggleAccept(cut.temp_id); }}
														title="Accept"
													>
														<Check class="size-3.5" />
													</button>
													<button
														class="size-7 rounded-full flex items-center justify-center transition {isRejected ? 'bg-destructive text-white' : 'bg-card/90 hover:bg-destructive/20 text-destructive'}"
														onclick={(e) => { e.stopPropagation(); toggleReject(cut.temp_id); }}
														title="Reject"
													>
														<X class="size-3.5" />
													</button>
												</div>
											{/if}
										{/if}
										</div>
									{/each}
								</div>
							{/each}
						</div>
					</div>
				</div>

				<!--
					Sidebar mode is keyed by `proposedCuts.length`, not only by `step`.
					This lets users inspect and edit generated cards even if they switch steps manually.
				-->
				<div class="w-[380px] shrink-0 border-l border-border bg-card overflow-y-auto flex flex-col">
					{#if proposedCuts.length === 0}
						<div class="p-4 space-y-4">
							<h3 class="font-bold text-sm uppercase text-muted-foreground tracking-wider">Auto-cutter</h3>

							<div class="rounded-lg border border-primary/20 bg-primary/5 p-3 space-y-2">
								<p class="text-xs font-semibold text-foreground flex items-center gap-1.5">
									<Sparkles class="size-3.5 text-primary shrink-0" />
									Reliable segmentation
								</p>
								<p class="text-[11px] text-muted-foreground leading-relaxed">
									Server uses your <strong>chapter tree</strong> as anchors, calibrates gaps per book, splits at semantic boundaries, adds <strong>figure</strong> Q/A pairs, removes overlaps, and auto-excludes TOC and front/back matter when chapters are known.
								</p>
								<label class="flex items-start gap-2 cursor-pointer text-[11px] text-muted-foreground">
									<input
										type="checkbox"
										class="mt-0.5 rounded border-border"
										bind:checked={useLegacyCutter}
									/>
									<span>Use legacy cutter only (no reliable pipeline — for debugging).</span>
								</label>
							</div>

							<!-- ═══ Primary: Auto-detect Sections ═══ -->
							<div class="rounded-lg border border-border p-3 space-y-2 bg-muted/30">
								<p class="text-xs font-medium">Auto-detect Sections</p>
								<p class="text-[11px] text-muted-foreground">
									Finds section headings by font size, boldness and whitespace gaps. Each heading becomes a card front; the content below becomes the answer. Uses the reliable pipeline unless you checked legacy above.
								</p>
								<Button class="w-full gap-2" onclick={autoDetectSections} disabled={calibrating}>
									{#if calibrating}
										<Loader2 class="size-4 animate-spin" />
										Detecting sections...
									{:else}
										<Zap class="size-4" />
										Detect Sections
									{/if}
								</Button>
							</div>

							<!-- ═══ Secondary: CV Auto Cards Maker ═══ -->
							<div class="rounded-lg border border-border p-3 space-y-3 bg-muted/30">
								<p class="text-xs font-medium">CV Auto Cards Maker</p>
								<p class="text-[11px] text-muted-foreground">
									Vision-first heading detection. Uses font size, whitespace isolation, visual block analysis and colour signals. Best for difficult PDFs.
								</p>
								<!-- Confidence slider -->
								<div class="space-y-1">
									<div class="flex items-center justify-between">
										<span class="text-[11px] text-muted-foreground">Sensitivity</span>
										<span class="text-[11px] font-mono text-foreground">{Math.round(cvMinConfidence * 100)}%</span>
									</div>
									<input
										type="range"
										min="0.10"
										max="0.90"
										step="0.05"
										bind:value={cvMinConfidence}
										class="w-full accent-primary"
										disabled={calibrating}
									/>
									<div class="flex justify-between text-[10px] text-muted-foreground">
										<span>More headings</span>
										<span>Fewer headings</span>
									</div>
								</div>
								<Button class="w-full gap-2" variant="outline" onclick={cvAutoCardsGenerate} disabled={calibrating}>
									{#if calibrating}
										<Loader2 class="size-4 animate-spin" />
										Analysing visually...
									{:else}
										<ScanEye class="size-4" />
										CV Auto Cards
									{/if}
								</Button>
							</div>

							<!-- ═══ Tertiary: Detect Questions ═══ -->
							<details class="border-t border-border pt-3">
								<summary class="text-xs font-medium text-muted-foreground cursor-pointer">Or detect questions (? / directives)</summary>
								<div class="mt-2 space-y-2">
									<p class="text-[11px] text-muted-foreground">
										Scans for lines ending with <strong>?</strong> or starting with directive verbs (Explain, Define, Compare…).
									</p>
									<Button class="w-full gap-2" variant="outline" onclick={detectQuestions} disabled={calibrating}>
										{#if calibrating}
											<Loader2 class="size-4 animate-spin" />
											Scanning...
										{:else}
											<Zap class="size-4" />
											Detect Questions
										{/if}
									</Button>
								</div>
							</details>

							<!-- ═══ Tertiary: Draw & calibrate ═══ -->
							<details class="border-t border-border pt-3">
							<summary class="text-xs font-medium text-muted-foreground cursor-pointer">Or draw & calibrate (visual CV)</summary>
							<div class="space-y-3 mt-2">
							<p class="text-xs text-muted-foreground">
								<strong>Draw on the PDF</strong>: choose Q or A, then drag on the page. The model will learn from your regions and find similar headings.
							</p>

							<div class="space-y-2">
								<span class="text-xs font-medium text-muted-foreground">Draw mode</span>
								<div class="flex gap-2">
									<Button
										variant={drawMode === 'heading' ? 'default' : 'outline'}
										size="sm"
										class="flex-1 gap-1"
										onclick={() => drawMode = drawMode === 'heading' ? null : 'heading'}
									>
										<span class="text-success">Q</span> Question
									</Button>
									<Button
										variant={drawMode === 'content' ? 'default' : 'outline'}
										size="sm"
										class="flex-1 gap-1"
										onclick={() => drawMode = drawMode === 'content' ? null : 'content'}
									>
										<span class="text-primary">A</span> Answer
									</Button>
								</div>
								<p class="text-[11px] text-muted-foreground">
									{drawMode ? 'Drag on the PDF to add a region.' : 'Pick Q or A, then drag on the PDF.'}
								</p>
							</div>

							{#if calibrationGroups.length > 0}
								<div class="space-y-2">
									<div class="flex items-center justify-between">
										<span class="text-xs font-medium text-muted-foreground">{calibrationGroups.length} regions ({headingRegionCount} Q)</span>
										<Button variant="ghost" size="sm" class="h-7 text-xs" onclick={clearCalibrationRegions}>Clear</Button>
									</div>
									<Button
										class="w-full gap-2"
										onclick={calibrateFromDrawnSelection}
										disabled={calibrating || headingRegionCount < 2}
									>
										{#if calibrating}
											<Loader2 class="size-4 animate-spin" />
											Calibrating & detecting...
										{:else}
											<Sparkles class="size-4" />
											Calibrate from my selection
										{/if}
									</Button>
									<p class="text-[11px] text-muted-foreground">
										Need at least 2 <strong>question</strong> (Q) regions. CV will then detect similar headings and build cards.
									</p>
									<p class="text-[11px] text-muted-foreground border-t border-border pt-2 mt-2">
										Hover a region and drag top/bottom edge to resize. Click to select, Delete to remove. Escape to clear selection.
									</p>
								</div>
							{/if}

							<!-- Alternative: use heading tree -->
							<details class="pt-2 border-t border-border">
								<summary class="text-xs font-medium text-muted-foreground cursor-pointer">Or use detected headings</summary>
								{#if headings.length === 0}
									<Button class="w-full mt-2 gap-2" variant="outline" size="sm" onclick={detectHeadings} disabled={detecting}>
										{#if detecting}<Loader2 class="size-4 animate-spin" />{:else}<Wand2 class="size-4" />{/if}
										Detect Headings
									</Button>
								{:else}
									<div class="mt-2 flex gap-2 flex-wrap">
										<Button variant="outline" size="sm" onclick={selectAll}>All</Button>
										<Button variant="outline" size="sm" onclick={selectNone}>None</Button>
										<Button variant="outline" size="sm" onclick={detectHeadings} disabled={detecting}>Re-detect</Button>
									</div>
									<div class="rounded-lg border border-border overflow-hidden divide-y divide-border max-h-[180px] overflow-y-auto mt-2">
										{#each headings as node (node.id)}
											{@render headingNode(node, 0)}
										{/each}
									</div>
									<Button variant="outline" class="w-full mt-2 gap-2" size="sm" onclick={calibrateAndDetect} disabled={calibrating || selectedHeadingIds.size < 2}>
										<Sparkles class="size-4" /> Use tree selection & detect
									</Button>
									<Button variant="ghost" class="w-full gap-2" size="sm" onclick={generateCuts} disabled={calibrating || selectedHeadingIds.size === 0}>
										<Zap class="size-4" /> Generate from tree only
									</Button>
								{/if}
							</details>
							</div>
							</details>
						</div>
					{:else}
						<!-- Card list / cut detail -->
						{#if selectedProposedCut}
						<div class="p-6 space-y-5">
							<div class="flex items-center justify-between">
								<h3 class="font-bold text-lg">Cut Detail</h3>
								<Button variant="ghost" size="icon" onclick={() => selectedProposedCut = null}>
									<X class="size-4" />
								</Button>
							</div>

							<div class="space-y-3">
								<div>
									<span class="text-xs font-bold uppercase text-muted-foreground">Role</span>
									<div class="grid grid-cols-3 gap-1.5 mt-1">
										<Button
											variant={selectedProposedCut.section_type === 'front' ? 'default' : 'outline'}
											size="sm"
											class="text-xs"
											onclick={() => setSectionType(selectedProposedCut!.temp_id, 'front')}
										>Question</Button>
										<Button
											variant={selectedProposedCut.section_type === 'back' ? 'default' : 'outline'}
											size="sm"
											class="text-xs"
											onclick={() => setSectionType(selectedProposedCut!.temp_id, 'back')}
										>Answer</Button>
										<Button
											variant={selectedProposedCut.section_type === 'exclude' ? 'secondary' : 'outline'}
											size="sm"
											class="text-xs"
											onclick={() => setSectionType(selectedProposedCut!.temp_id, 'exclude')}
										>Excluded</Button>
									</div>
									{#if selectedProposedCut.card_index >= 0}
										<span class="text-xs font-mono text-muted-foreground mt-1 block">Card #{selectedProposedCut.card_index + 1}</span>
									{/if}
								</div>
								{#if selectedProposedCut.section_type === 'back'}
									<div>
										<span class="text-xs font-bold uppercase text-muted-foreground">Type</span>
										<p class="text-sm font-medium capitalize">{getCutSemanticType(selectedProposedCut)}</p>
									</div>
									<div>
										<span class="text-xs font-bold uppercase text-muted-foreground">Suitability</span>
										<div class="flex items-center gap-2 mt-1">
											<Badge variant="outline" class={LABEL_COLORS[selectedProposedCut.suitability_label]}>{selectedProposedCut.suitability_label}</Badge>
											<span class="text-sm font-mono">{(selectedProposedCut.suitability_score * 100).toFixed(0)}%</span>
										</div>
									</div>
									<div>
										<span class="text-xs font-bold uppercase text-muted-foreground">Semantic Confidence</span>
										<p class="text-sm font-mono">
											{selectedProposedCut.semantic_confidence != null
												? `${(selectedProposedCut.semantic_confidence * 100).toFixed(0)}%`
												: 'N/A'}
										</p>
									</div>
								{/if}
								{#if selectedProposedCut.section_type === 'front' && selectedProposedCut.heading_confidence != null}
									<div>
										<span class="text-xs font-bold uppercase text-muted-foreground">Heading Confidence</span>
										<div class="flex items-center gap-2 mt-1">
											<Badge variant="outline">{(selectedProposedCut.heading_confidence * 100).toFixed(0)}%</Badge>
											{#if selectedProposedCut.heading_detection_source}
												<span class="text-xs text-muted-foreground">{selectedProposedCut.heading_detection_source}</span>
											{/if}
										</div>
									</div>
									<div>
										<span class="text-xs font-bold uppercase text-muted-foreground">Detected By</span>
										<div class="mt-1 grid grid-cols-2 gap-2 text-xs">
											<div class="rounded-md border border-border bg-muted/40 px-2 py-1">
												<div class="text-muted-foreground">font</div>
												<div class="font-mono">{selectedProposedCut.heading_font_score != null ? (selectedProposedCut.heading_font_score * 100).toFixed(0) : '0'}%</div>
											</div>
											<div class="rounded-md border border-border bg-muted/40 px-2 py-1">
												<div class="text-muted-foreground">spacing</div>
												<div class="font-mono">{selectedProposedCut.heading_spacing_score != null ? (selectedProposedCut.heading_spacing_score * 100).toFixed(0) : '0'}%</div>
											</div>
											<div class="rounded-md border border-border bg-muted/40 px-2 py-1">
												<div class="text-muted-foreground">numbering</div>
												<div class="font-mono">{selectedProposedCut.heading_numbering_score != null ? (selectedProposedCut.heading_numbering_score * 100).toFixed(0) : '0'}%</div>
											</div>
											<div class="rounded-md border border-border bg-muted/40 px-2 py-1">
												<div class="text-muted-foreground">book consistency</div>
												<div class="font-mono">{selectedProposedCut.heading_book_consistency_score != null ? (selectedProposedCut.heading_book_consistency_score * 100).toFixed(0) : '0'}%</div>
											</div>
										</div>
									</div>
								{/if}
								<div>
									<span class="text-xs font-bold uppercase text-muted-foreground">Heading Path</span>
									<p class="text-sm text-muted-foreground">{selectedProposedCut.heading_path || 'N/A'}</p>
								</div>
								<div>
									<span class="text-xs font-bold uppercase text-muted-foreground">Page</span>
									<p class="text-sm">
										{selectedProposedCut.end_page != null && selectedProposedCut.end_page > selectedProposedCut.page_number
											? `Pages ${selectedProposedCut.page_number}–${selectedProposedCut.end_page}`
											: selectedProposedCut.page_number}
									</p>
								</div>
								{#if selectedProposedCut.keywords.length > 0}
									<div>
										<span class="text-xs font-bold uppercase text-muted-foreground">Keywords</span>
										<div class="flex flex-wrap gap-1 mt-1">
											{#each selectedProposedCut.keywords as kw}
												<Badge variant="secondary" class="text-xs">{kw}</Badge>
											{/each}
										</div>
									</div>
								{/if}
								{#if selectedProposedCut.text_preview}
									<div>
										<span class="text-xs font-bold uppercase text-muted-foreground">Preview</span>
										<p class="text-xs text-muted-foreground mt-1 leading-relaxed line-clamp-6">{selectedProposedCut.text_preview}</p>
									</div>
								{/if}
							</div>

							{#if selectedProposedCut.section_type !== 'exclude'}
								<div class="flex gap-2">
									<Button
										variant={acceptedIds.has(selectedProposedCut.temp_id) ? 'default' : 'outline'}
										class="flex-1 gap-2"
										onclick={() => toggleAccept(selectedProposedCut!.temp_id)}
									>
										<Check class="size-4" />
										{acceptedIds.has(selectedProposedCut.temp_id) ? 'Accepted' : 'Accept'}
									</Button>
									<Button
										variant={rejectedIds.has(selectedProposedCut.temp_id) ? 'destructive' : 'outline'}
										class="flex-1 gap-2"
										onclick={() => toggleReject(selectedProposedCut!.temp_id)}
									>
										<X class="size-4" />
										{rejectedIds.has(selectedProposedCut.temp_id) ? 'Rejected' : 'Reject'}
									</Button>
								</div>

								{#if selectedProposedCut.card_index >= 0}
									<Button
										variant="outline"
										class="w-full gap-2"
										onclick={() => toggleCardAccept(selectedProposedCut!.card_index)}
									>
										Toggle entire card #{selectedProposedCut.card_index + 1}
									</Button>
								{/if}
							{/if}
						</div>
					{:else}
						<div class="p-4 space-y-4">
							<div>
								<h3 class="font-bold text-sm uppercase text-muted-foreground tracking-wider">Heading Review</h3>
								<p class="mt-1 text-xs text-muted-foreground">Sparse headings on top, every generated cut listed underneath for direct inspection.</p>
							</div>
							{#each headingGroups as group (group.cardIndex)}
								{@const heading = group.heading}
								{@const allAccepted = group.actionableCount > 0 && group.acceptedCount === group.actionableCount}
								<div class="rounded-xl border border-border bg-muted/20">
									<div class="border-b border-border px-4 py-3">
										<div class="flex items-start gap-3">
											<button
												class="flex-1 text-left"
												onclick={() => { if (heading) selectedProposedCut = heading; }}
											>
												<div class="flex items-center gap-2">
													<span class="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-success text-success-foreground">Heading</span>
													<span class="text-xs font-mono text-muted-foreground">#{group.cardIndex + 1}</span>
													{#if allAccepted}
														<Check class="size-3.5 text-success shrink-0" />
													{/if}
												</div>
												<p class="mt-2 text-sm font-medium leading-snug">{heading?.text_preview || `Heading ${group.cardIndex + 1}`}</p>
												<div class="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
													<span>{group.cuts.length} cut{group.cuts.length !== 1 ? 's' : ''}</span>
													<span>{group.endPage > group.startPage ? `pp. ${group.startPage}-${group.endPage}` : `p. ${group.startPage}`}</span>
													{#if heading?.heading_confidence != null}
														<span class="rounded-full border border-border bg-background px-2 py-0.5 font-mono">
															{(heading.heading_confidence * 100).toFixed(0)}%
														</span>
													{/if}
												</div>
											</button>
											{#if heading?.card_index != null && heading.card_index >= 0}
												<Button variant="outline" size="sm" class="shrink-0" onclick={() => toggleCardAccept(heading.card_index)}>
													Toggle
												</Button>
											{/if}
										</div>
										{#if heading?.heading_confidence != null}
											<div class="mt-3 grid grid-cols-2 gap-2 text-[11px]">
												<div class="rounded-md border border-border bg-background px-2 py-1">
													<div class="text-muted-foreground">font_score</div>
													<div class="font-mono">{heading.heading_font_score != null ? (heading.heading_font_score * 100).toFixed(0) : '0'}%</div>
												</div>
												<div class="rounded-md border border-border bg-background px-2 py-1">
													<div class="text-muted-foreground">spacing_score</div>
													<div class="font-mono">{heading.heading_spacing_score != null ? (heading.heading_spacing_score * 100).toFixed(0) : '0'}%</div>
												</div>
												<div class="rounded-md border border-border bg-background px-2 py-1">
													<div class="text-muted-foreground">numbering_score</div>
													<div class="font-mono">{heading.heading_numbering_score != null ? (heading.heading_numbering_score * 100).toFixed(0) : '0'}%</div>
												</div>
												<div class="rounded-md border border-border bg-background px-2 py-1">
													<div class="text-muted-foreground">book_consistency_score</div>
													<div class="font-mono">{heading.heading_book_consistency_score != null ? (heading.heading_book_consistency_score * 100).toFixed(0) : '0'}%</div>
												</div>
											</div>
										{/if}
									</div>

									<div class="divide-y divide-border">
										{#if group.cuts.length === 0}
											<div class="px-4 py-3 text-xs text-muted-foreground">No child cuts generated under this heading.</div>
										{:else}
											{#each group.cuts as cut (cut.temp_id)}
												{@const isAccepted = acceptedIds.has(cut.temp_id)}
												{@const isRejected = rejectedIds.has(cut.temp_id)}
												<button
													class="w-full px-4 py-3 text-left transition hover:bg-muted/40 {isRejected ? 'opacity-45' : ''}"
													onclick={() => selectedProposedCut = cut}
												>
													<div class="flex items-start gap-3">
														<div class="pt-0.5">
															<span class="text-[10px] font-mono rounded-full border border-border bg-background px-2 py-0.5">
																#{cut.section_order + 1}
															</span>
														</div>
														<div class="min-w-0 flex-1">
															<div class="flex flex-wrap items-center gap-2">
																<span class="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded {getSectionBadge(cut)}">{SECTION_LABELS[cut.section_type]}</span>
																<span class="text-xs capitalize">{getCutSemanticType(cut)}</span>
																<span class="text-xs font-mono text-muted-foreground">
																	{cut.semantic_confidence != null ? `${(cut.semantic_confidence * 100).toFixed(0)}%` : 'n/a'}
																</span>
																<span class="text-xs text-muted-foreground">{getPageRangeLabel(cut)}</span>
															</div>
															<p class="mt-1 text-xs leading-relaxed text-muted-foreground line-clamp-2">{getCutPreview(cut)}</p>
														</div>
														<div class="shrink-0 pt-0.5">
															{#if isAccepted}
																<Check class="size-4 text-success" />
															{:else if isRejected}
																<X class="size-4 text-destructive" />
															{/if}
														</div>
													</div>
												</button>
											{/each}
										{/if}
									</div>
								</div>
							{/each}
						</div>
						{/if}
					{/if}
				</div>
			</div>
		{/if}

		<!--
			Final step avoids heavy interaction logic and focuses on summary + export actions.
			If this section grows, prefer additional derived values over new mutable state.
		-->
		{#if step === 'review'}
			<div class="max-w-3xl mx-auto px-8 py-8 space-y-6">
				<div class="text-center">
					<div class="inline-flex size-16 items-center justify-center rounded-full bg-success/10 text-success mb-4">
						<Check class="size-8" />
					</div>
					<h2 class="text-2xl font-bold">Cards Saved</h2>
					<p class="text-muted-foreground mt-1">Your question/answer cards have been saved and are ready for export.</p>
				</div>

				<div class="grid grid-cols-4 gap-4">
					<div class="bg-card rounded-xl border border-border p-6 text-center">
						<div class="text-3xl font-bold tabular-nums text-primary">{acceptedCardCount()}</div>
						<div class="text-sm text-muted-foreground mt-1">Cards</div>
					</div>
					<div class="bg-card rounded-xl border border-border p-6 text-center">
						<div class="text-3xl font-bold tabular-nums text-success">{acceptedCuts.filter(c => c.section_type === 'front').length}</div>
						<div class="text-sm text-muted-foreground mt-1">Questions</div>
					</div>
					<div class="bg-card rounded-xl border border-border p-6 text-center">
						<div class="text-3xl font-bold tabular-nums text-primary">{acceptedCuts.filter(c => c.section_type === 'back').length}</div>
						<div class="text-sm text-muted-foreground mt-1">Answers</div>
					</div>
					<div class="bg-card rounded-xl border border-border p-6 text-center">
						<div class="text-3xl font-bold tabular-nums">{book.total_pages}</div>
						<div class="text-sm text-muted-foreground mt-1">Pages</div>
					</div>
				</div>

				<div class="flex items-center justify-center gap-4">
					<Button variant="outline" size="lg" onclick={() => goto(`/tb/books/${bookId}/anki-builder`)} class="gap-2">
						Open in Ankify
					</Button>
					<Button size="lg" onclick={exportDeck} disabled={exporting} class="gap-2">
						{#if exporting}
							<Loader2 class="size-4 animate-spin" />
							Exporting...
						{:else}
							<Download class="size-4" />
							Export to Anki
						{/if}
					</Button>
				</div>
			</div>
		{/if}
	</div>
{/if}

<!--
	Recursive heading row renderer used by the detected heading tree.
	Maintain keying by `node.id` to keep checkbox and collapse state stable during updates.
-->
{#snippet headingNode(node: ChapterTreeNode, depth: number)}
	{@const hasChildren = node.children?.length > 0}
	{@const collapsed = collapsedIds.has(node.id)}
	{@const selected = selectedHeadingIds.has(node.id)}

	<div>
		<div
			class="flex items-center gap-2 px-5 py-2.5 hover:bg-muted/50 transition group"
			style="padding-left: {20 + depth * 24}px"
		>
			{#if hasChildren}
				<button type="button" onclick={() => toggleCollapse(node.id)} class="p-0.5 rounded hover:bg-muted transition shrink-0">
					<ChevronRight class="size-4 text-muted-foreground transition-transform {collapsed ? '' : 'rotate-90'}" />
				</button>
			{:else}
				<div class="w-5 shrink-0"></div>
			{/if}

			<input
				type="checkbox"
				checked={selected}
				onchange={() => toggleHeading(node.id)}
				class="w-4 h-4 rounded border-border text-primary shrink-0"
			/>

			<div class="flex-1 min-w-0 flex items-center gap-2">
				{#if node.local_index}
					<span class="text-xs text-muted-foreground font-mono shrink-0">{node.local_index}</span>
				{/if}
				<span class="text-sm text-foreground truncate">{node.title}</span>
				<span class="px-1.5 py-0.5 rounded text-[9px] font-medium border shrink-0 {LEVEL_COLORS[node.level]}">
					{LEVEL_LABELS[node.level]}
				</span>
			</div>

			<span class="text-xs text-muted-foreground shrink-0 tabular-nums">p.{node.start_page}</span>

			{#if node.confidence < 0.7}
				<span class="text-[10px] text-warning bg-warning/10 px-1.5 py-0.5 rounded border border-warning/20 shrink-0">
					{(node.confidence * 100).toFixed(0)}%
				</span>
			{/if}
		</div>

		{#if hasChildren && !collapsed}
			{#each node.children as child (child.id)}
				{@render headingNode(child, depth + 1)}
			{/each}
		{/if}
	</div>
{/snippet}
