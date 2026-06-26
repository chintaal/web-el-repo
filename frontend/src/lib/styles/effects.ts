/**
 * EFFECTS & MOTION
 *
 * Interaction polish — hover lifts, transitions, press effects.
 * Reference layout.css CSS vars for timing so the whole app
 * stays temporally consistent.
 *
 * Every interactive surface should pull from here rather than
 * writing ad-hoc duration/easing strings.
 */

// ── Transitions ─────────────────────────────────────────────────────────────

export const transition = {
	/** 150ms — micro interactions: icon colour, border colour */
	fast: 'transition-[color,background-color,opacity,transform,box-shadow] duration-[var(--transition-fast,150ms)]',
	/** 200ms — standard: background, opacity, scale */
	base: 'transition-[color,background-color,opacity,transform,box-shadow] duration-[var(--transition-base,200ms)]',
	/** 300ms — emphasis: shadow lift, slide-in panels */
	smooth: 'transition-[color,background-color,opacity,transform,box-shadow] duration-[var(--transition-smooth,300ms)]',
	/** Shadow only — for card hover */
	shadow: 'transition-shadow duration-200'
} as const;

// ── Hover effects ───────────────────────────────────────────────────────────

export const hover = {
	/** Subtle lift for cards — combine with transition.shadow */
	lift: 'hover:-translate-y-0.5 hover:shadow-[var(--card-shadow-hover)]',
	/** Scale-up for interactive icon buttons */
	scale: 'hover:scale-105',
	/** Dim for secondary actions */
	dim: 'hover:opacity-75',
	/** Background highlight for list rows */
	row: 'hover:bg-accent/60 rounded-lg',
	/** Background highlight for sidebar items */
	sidebar: 'hover:bg-sidebar-accent hover:text-sidebar-accent-foreground'
} as const;

// ── Press effects ───────────────────────────────────────────────────────────

export const press = {
	/** Subtle press-down for all interactive elements */
	sm: 'active:scale-[0.98]',
	/** Stronger press for large buttons */
	md: 'active:scale-[0.96]'
} as const;

// ── Entrance animations ─────────────────────────────────────────────────────
// Uses tw-animate-css (already imported in layout.css).

export const enter = {
	/** Standard page / section fade in */
	fade: 'animate-in fade-in duration-200',
	/** Slide up from below — for modal/panel content */
	slideUp: 'animate-in slide-in-from-bottom-4 duration-300',
	/** Slide down — for dropdowns */
	slideDown: 'animate-in slide-in-from-top-2 duration-150',
	/** Zoom into view — for dialogs */
	zoom: 'animate-in zoom-in-95 duration-200'
} as const;

// ── Focus rings ─────────────────────────────────────────────────────────────

export const focus = {
	/** Standard interactive element ring */
	ring: 'focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:border-ring',
	/** Inset ring for inputs within cards */
	inset: 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring/50'
} as const;
