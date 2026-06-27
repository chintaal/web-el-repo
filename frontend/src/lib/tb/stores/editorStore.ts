/**
 * Universal Editor Store — centralized state for cut editing interactions.
 *
 * Manages: selection, draw mode, resize mode, multi-select, keyboard shortcuts,
 * snapping, and interaction modes.
 *
 * This store does NOT hold cuts themselves (that's cutStore.ts).
 * It tracks which cut(s) are selected, what tool/mode is active,
 * and transient drawing/resize state.
 */
import { writable, derived, get } from 'svelte/store';
import type { Cut } from '$lib/api/types';

// ── Types ─────────────────────────────────────────────────────────────────────

export type EditorTool = 'select' | 'draw' | 'pan' | 'region-rect' | 'region-poly' | 'region-tri';
/** Top-level document mode shared by the unified editor shell (Cuts canvas vs Knowledge-Tree canvas). */
export type EditorMode = 'cuts' | 'tree';
/** Interaction context within cuts mode: editing cut boxes vs annotating Q/A regions on a selected cut. */
export type InteractionMode = 'edit' | 'region-annotate';
export type DrawMode = 'click-drag' | 'double-click' | 'continuous';
export type SectionDrawMode = 'front' | 'back' | 'exclude';
export type ResizeEdge = 'top' | 'bottom' | 'left' | 'right' | 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right';

export interface DrawState {
	/** Whether the user is currently drawing a new cut. */
	active: boolean;
	/** Start coordinates (page-relative). */
	startX: number;
	startY: number;
	startPage: number;
	/** Current drag coordinates (page-relative). */
	currentX: number;
	currentY: number;
	currentPage: number;
}

export interface ResizeState {
	/** Whether the user is resizing a cut. */
	active: boolean;
	/** The cut being resized. */
	cutId: number | null;
	/** Which edge/corner is being dragged. */
	edge: ResizeEdge | null;
	/** Original cut geometry before resize started. */
	originalGeometry: { x: number; y: number; width: number; height: number } | null;
}

export interface MoveState {
	/** Whether the user is moving a cut. */
	active: boolean;
	cutId: number | null;
	/** Offset from cursor to cut origin at drag start. */
	offsetX: number;
	offsetY: number;
	/** Original position before move started. */
	originalX: number;
	originalY: number;
}

export interface EditorState {
	/** Active tool. */
	tool: EditorTool;
	/** Top-level document mode: cut-based canvas vs knowledge-tree canvas. */
	mode: EditorMode;
	/** Interaction context within cuts mode: edit cut boxes vs annotate Q/A regions. */
	interactionMode: InteractionMode;
	/** Section type for newly drawn cuts. */
	sectionDrawMode: SectionDrawMode;
	/** How clicks create cuts. */
	drawMode: DrawMode;
	/** Whether the editor accepts interactions (false = read-only preview). */
	enabled: boolean;
	/** Currently selected cut IDs. */
	selectedIds: Set<number>;
	/** The primary (last-clicked) selected cut ID. */
	primarySelectedId: number | null;
	/** Transient draw state. */
	draw: DrawState;
	/** Transient resize state. */
	resize: ResizeState;
	/** Transient move state. */
	move: MoveState;
	/** Snap to grid / other cuts enabled. */
	snapEnabled: boolean;
	/** Grid snap increment (in page-relative coordinates, e.g. 0.01 = 1%). */
	snapIncrement: number;
	/** Show crosshair cursor. */
	showCrosshair: boolean;
	/** Cursor position in page-relative coords. */
	cursorX: number | null;
	cursorY: number | null;
}

// ── Store factory ─────────────────────────────────────────────────────────────

function createEditorStore() {
	const blankDraw: DrawState = {
		active: false,
		startX: 0, startY: 0, startPage: 0,
		currentX: 0, currentY: 0, currentPage: 0,
	};
	const blankResize: ResizeState = {
		active: false,
		cutId: null,
		edge: null,
		originalGeometry: null,
	};
	const blankMove: MoveState = {
		active: false,
		cutId: null,
		offsetX: 0, offsetY: 0,
		originalX: 0, originalY: 0,
	};

	const blank: EditorState = {
		tool: 'select',
		mode: 'cuts',
		interactionMode: 'edit',
		sectionDrawMode: 'front',
		drawMode: 'click-drag',
		enabled: true,
		selectedIds: new Set(),
		primarySelectedId: null,
		draw: { ...blankDraw },
		resize: { ...blankResize },
		move: { ...blankMove },
		snapEnabled: true,
		snapIncrement: 0.005,
		showCrosshair: false,
		cursorX: null,
		cursorY: null,
	};

	const { subscribe, set, update } = writable<EditorState>(blank);

	return {
		subscribe,

		// ── Configuration ─────────────────────────────────────────────────

		setTool(tool: EditorTool) {
			update(s => ({
				...s,
				tool,
				showCrosshair: tool === 'draw' || tool.startsWith('region-'),
				// Cancel any in-progress interactions
				draw: { ...blankDraw },
				resize: { ...blankResize },
				move: { ...blankMove },
			}));
		},

		setEnabled(enabled: boolean) {
			update(s => ({ ...s, enabled }));
		},

		setSectionDrawMode(mode: SectionDrawMode) {
			update(s => ({ ...s, sectionDrawMode: mode }));
		},

		setDrawMode(mode: DrawMode) {
			update(s => ({ ...s, drawMode: mode }));
		},

		/** Switch the top-level document mode (cuts canvas vs knowledge-tree canvas). */
		setMode(mode: EditorMode) {
			update(s => ({ ...s, mode }));
		},

		/** Switch the interaction context within cuts mode (edit vs region-annotate). */
		setInteractionMode(interactionMode: InteractionMode) {
			update(s => ({ ...s, interactionMode }));
		},

		setSnapEnabled(enabled: boolean) {
			update(s => ({ ...s, snapEnabled: enabled }));
		},

		reset() {
			set(blank);
		},

		// ── Selection ─────────────────────────────────────────────────────

		selectCut(cutId: number, addToSelection = false) {
			update(s => {
				if (addToSelection) {
					const newSet = new Set(s.selectedIds);
					if (newSet.has(cutId)) {
						newSet.delete(cutId);
						return {
							...s,
							selectedIds: newSet,
							primarySelectedId: newSet.size > 0 ? [...newSet][newSet.size - 1] : null,
						};
					}
					newSet.add(cutId);
					return { ...s, selectedIds: newSet, primarySelectedId: cutId };
				}
				return {
					...s,
					selectedIds: new Set([cutId]),
					primarySelectedId: cutId,
				};
			});
		},

		deselectAll() {
			update(s => ({
				...s,
				selectedIds: new Set(),
				primarySelectedId: null,
			}));
		},

		selectAll(cutIds: number[]) {
			update(s => ({
				...s,
				selectedIds: new Set(cutIds),
				primarySelectedId: cutIds.length > 0 ? cutIds[cutIds.length - 1] : null,
			}));
		},

		// ── Drawing ───────────────────────────────────────────────────────

		startDraw(x: number, y: number, page: number) {
			update(s => ({
				...s,
				draw: {
					active: true,
					startX: x, startY: y, startPage: page,
					currentX: x, currentY: y, currentPage: page,
				},
			}));
		},

		updateDraw(x: number, y: number, page: number) {
			update(s => {
				if (!s.draw.active) return s;
				return {
					...s,
					draw: { ...s.draw, currentX: x, currentY: y, currentPage: page },
				};
			});
		},

		finishDraw(): { x: number; y: number; width: number; height: number; page: number } | null {
			const state = get({ subscribe });
			if (!state.draw.active) return null;

			const { startX, startY, startPage, currentX, currentY } = state.draw;
			const x = Math.min(startX, currentX);
			const y = Math.min(startY, currentY);
			const width = Math.abs(currentX - startX);
			const height = Math.abs(currentY - startY);

			update(s => ({ ...s, draw: { ...blankDraw } }));

			if (width < 0.01 || height < 0.005) return null; // too small
			return { x, y, width, height, page: startPage };
		},

		cancelDraw() {
			update(s => ({ ...s, draw: { ...blankDraw } }));
		},

		// ── Resizing ──────────────────────────────────────────────────────

		startResize(cutId: number, edge: ResizeEdge, geometry: { x: number; y: number; width: number; height: number }) {
			update(s => ({
				...s,
				resize: {
					active: true,
					cutId,
					edge,
					originalGeometry: { ...geometry },
				},
			}));
		},

		finishResize() {
			update(s => ({ ...s, resize: { ...blankResize } }));
		},

		cancelResize() {
			update(s => ({ ...s, resize: { ...blankResize } }));
		},

		// ── Moving ────────────────────────────────────────────────────────

		startMove(cutId: number, offsetX: number, offsetY: number, originalX: number, originalY: number) {
			update(s => ({
				...s,
				move: { active: true, cutId, offsetX, offsetY, originalX, originalY },
			}));
		},

		finishMove() {
			update(s => ({ ...s, move: { ...blankMove } }));
		},

		cancelMove() {
			update(s => ({ ...s, move: { ...blankMove } }));
		},

		// ── Cursor ────────────────────────────────────────────────────────

		setCursor(x: number | null, y: number | null) {
			update(s => ({ ...s, cursorX: x, cursorY: y }));
		},

		// ── Snap helpers ──────────────────────────────────────────────────

		snap(value: number): number {
			const state = get({ subscribe });
			if (!state.snapEnabled) return value;
			return Math.round(value / state.snapIncrement) * state.snapIncrement;
		},
	};
}

export const editorStore = createEditorStore();

// ── Derived ───────────────────────────────────────────────────────────────────

export const selectedCutIds = derived(editorStore, ($s) => $s.selectedIds);
export const primarySelectedCutId = derived(editorStore, ($s) => $s.primarySelectedId);
export const activeTool = derived(editorStore, ($s) => $s.tool);
export const isDrawing = derived(editorStore, ($s) => $s.draw.active);
export const isResizing = derived(editorStore, ($s) => $s.resize.active);
export const isMoving = derived(editorStore, ($s) => $s.move.active);
export const isEditorEnabled = derived(editorStore, ($s) => $s.enabled);
export const editorMode = derived(editorStore, ($s) => $s.mode);
export const interactionMode = derived(editorStore, ($s) => $s.interactionMode);
