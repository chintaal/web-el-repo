/**
 * LAYOUT CONSTANTS
 *
 * Page geometry, grid patterns, and spacing rhythm.
 * Every route that writes "mx-auto max-w-4xl px-6 py-8" should use this instead.
 * Changing page width or padding globally = edit this file.
 */

// ── Page containers ─────────────────────────────────────────────────────────

export const page = {
	/** Standard content page: max-width, centered, with vertical padding */
	base: 'mx-auto max-w-5xl px-6 py-8',
	/** Narrow: forms, settings, focused flows */
	narrow: 'mx-auto max-w-2xl px-6 py-8',
	/** Wide: dashboards, tables */
	wide: 'mx-auto max-w-7xl px-6 py-8',
	/** Full bleed: map, PDF cutter, canvas tools */
	full: 'w-full h-full',
	/** Page with section spacing applied */
	sectioned: 'mx-auto max-w-5xl px-6 py-8 space-y-10'
} as const;

// ── Section spacing ─────────────────────────────────────────────────────────

export const section = {
	base: 'space-y-6',
	tight: 'space-y-3',
	loose: 'space-y-10'
} as const;

// ── Grids ───────────────────────────────────────────────────────────────────

export const grid = {
	/** Two column — e.g. area cards on library page */
	cols2: 'grid grid-cols-1 gap-6 sm:grid-cols-2',
	/** Three column — default card grids */
	cols3: 'grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3',
	/** Four column — metric stats row */
	cols4: 'grid grid-cols-2 gap-4 sm:grid-cols-4',
	/** Sidebar + content split */
	sidebar: 'grid grid-cols-[260px_1fr] gap-6',
	/** Auto-fill cards: responsive without breakpoints */
	auto: 'grid gap-6 [grid-template-columns:repeat(auto-fill,minmax(280px,1fr))]'
} as const;

// ── App shell ───────────────────────────────────────────────────────────────

export const shell = {
	/** Full-height flex shell: sidebar | main */
	root: 'flex min-h-screen',
	/** Main content area in an app shell */
	main: 'flex flex-1 flex-col min-w-0 overflow-hidden',
	/** Sticky top header bar */
	header: 'sticky top-0 z-20 flex items-center border-b bg-card px-4 h-14',
	/** Scrollable content below header */
	content: 'flex-1 overflow-y-auto'
} as const;

// ── Stack / Flex helpers ────────────────────────────────────────────────────

export const stack = {
	/** Vertical flex, default gap */
	v: 'flex flex-col gap-4',
	/** Horizontal flex, vertically centered */
	h: 'flex items-center gap-4',
	/** Horizontal spread (space-between) */
	spread: 'flex items-center justify-between gap-4',
	/** Centered both axes */
	center: 'flex items-center justify-center'
} as const;
