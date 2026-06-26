/**
 * DESIGN TOKENS — Phase 1 foundation
 *
 * Semantic Tailwind utility classes backed by CSS custom properties in
 * routes/layout.css. Colors, motion, elevation, and blur live in CSS;
 * this file is the typed vocabulary agents and components consume.
 *
 * Visual governance: change a value here → changes everywhere.
 */

// ── Typography ──────────────────────────────────────────────────────────────
// Scale maps to --fs-* / --lh-* in layout.css (display → caption).

export const text = {
	display:
		'font-display text-[length:var(--fs-3xl)] font-bold tracking-tight leading-[var(--lh-tight)]',
	heading:
		'font-display text-[length:var(--fs-xl)] font-semibold tracking-tight leading-[var(--lh-tight)]',
	subheading:
		'font-display text-[length:var(--fs-lg)] font-semibold leading-[var(--lh-snug)]',
	body: 'text-[length:var(--fs-base)] leading-[var(--lh-normal)]',
	bodySm: 'text-[length:var(--fs-sm)] leading-[var(--lh-normal)]',
	caption: 'text-[length:var(--fs-xs)] text-muted-foreground leading-[var(--lh-snug)]',
	label: 'text-[length:var(--fs-sm)] font-medium leading-none',
	mono: 'font-mono text-[length:var(--fs-sm)] leading-[var(--lh-normal)]',
	reading:
		'font-reading text-[length:var(--fs-md)] max-w-[var(--reading-measure)] leading-[var(--reading-leading)]',
	error: 'text-[length:var(--fs-xs)] text-destructive',
	success: 'text-[length:var(--fs-xs)] text-success'
} as const;

// ── Density ─────────────────────────────────────────────────────────────────

export const control = {
	h: 'h-[var(--control-h)]',
	hSm: 'h-[var(--control-h-sm)]',
	px: 'px-[var(--control-px)]',
	row: 'h-[var(--row-h)]'
} as const;

// ── Spacing ─────────────────────────────────────────────────────────────────

export const space = {
	card: 'p-6',
	cardSm: 'p-4',
	section: 'space-y-6',
	tight: 'space-y-3',
	loose: 'space-y-10',
	gap: 'gap-4',
	gapSm: 'gap-2',
	gapLg: 'gap-6'
} as const;

// ── Radius ──────────────────────────────────────────────────────────────────

export const radius = {
	sm: 'rounded-md',
	md: 'rounded-lg',
	lg: 'rounded-xl',
	xl: 'rounded-2xl',
	full: 'rounded-full'
} as const;

// ── Elevation (4-level system) ──────────────────────────────────────────────
// Depth via shadow + backdrop-blur — not borders. See layout.css for values.

export const elevation = {
	flat: 'shadow-[var(--elevation-flat-shadow)]',
	raised: 'shadow-[var(--elevation-raised-shadow)] backdrop-blur-[var(--elevation-raised-blur)]',
	floating:
		'shadow-[var(--elevation-floating-shadow)] backdrop-blur-[var(--elevation-floating-blur)]',
	modal: 'shadow-[var(--elevation-modal-shadow)] backdrop-blur-[var(--elevation-modal-blur)]'
} as const;

export const elevationSurface = {
	flat: 'bg-[var(--elevation-flat-bg)]',
	raised: 'bg-[var(--elevation-raised-bg)]',
	floating: 'bg-[var(--elevation-floating-bg)]',
	modal: 'bg-[var(--elevation-modal-bg)]'
} as const;

/** Full elevation recipe: surface tint + shadow + blur */
export const elevationRecipe = {
	flat: `${elevationSurface.flat} ${elevation.flat}`,
	raised: `${elevationSurface.raised} ${elevation.raised}`,
	floating: `${elevationSurface.floating} ${elevation.floating}`,
	modal: `${elevationSurface.modal} ${elevation.modal}`
} as const;

// Legacy shadow aliases — prefer elevation.* for new code
export const shadow = {
	card: 'shadow-[var(--elevation-raised-shadow)]',
	cardHover: 'shadow-[var(--elevation-floating-shadow)]',
	popover: 'shadow-[var(--elevation-floating-shadow)]',
	subtle: 'shadow-[var(--elevation-flat-shadow)]',
	modal: 'shadow-[var(--elevation-modal-shadow)]'
} as const;

// ── Motion (CSS var references) ─────────────────────────────────────────────

export const motion = {
	durationFast: 'duration-[var(--motion-duration-fast)]',
	durationNormal: 'duration-[var(--motion-duration-normal)]',
	durationSlow: 'duration-[var(--motion-duration-slow)]',
	easeOut: 'ease-[var(--motion-ease-out)]',
	easeInOut: 'ease-[var(--motion-ease-in-out)]',
	easeSpring: 'ease-[var(--motion-ease-spring)]'
} as const;

// ── Surfaces ────────────────────────────────────────────────────────────────

export const surface = {
	base: 'bg-background text-foreground',
	card: 'bg-card text-card-foreground',
	muted: 'bg-muted text-muted-foreground',
	popover: 'bg-popover text-popover-foreground',
	sidebar: 'bg-sidebar text-sidebar-foreground',
	inset: 'bg-muted/50',
	primarySubtle: 'bg-primary/8 text-primary',
	successSubtle: 'bg-success/10 text-success',
	destructiveSubtle: 'bg-destructive/10 text-destructive',
	warningSubtle: 'bg-warning/10 text-warning-foreground'
} as const;

// ── Borders (restrained — prefer elevation for depth) ───────────────────────

export const border = {
	base: 'border border-border/60',
	subtle: 'border border-border/40',
	none: 'border-0',
	focus: 'ring-2 ring-ring ring-offset-2'
} as const;

// ── Composite helpers ───────────────────────────────────────────────────────

export const cardBase = [
	surface.card,
	radius.xl,
	elevationRecipe.raised,
	'transition-motion'
].join(' ');

export const cardHoverable = `${cardBase} hover:shadow-[var(--elevation-floating-shadow)]`;
