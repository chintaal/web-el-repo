/**
 * DESIGN TOKENS
 *
 * The typographic, spacing, surface, shadow, and border vocabulary of the app.
 * Colors live in routes/layout.css as CSS custom properties (OKLch).
 * These tokens wrap them in semantic Tailwind utility classes.
 *
 * Changing a value here changes it everywhere — that is the point.
 */

// ── Typography ──────────────────────────────────────────────────────────────

export const text = {
	display: 'font-display text-2xl font-semibold tracking-tight',
	heading: 'text-lg font-semibold tracking-tight',
	subheading: 'text-base font-semibold',
	body: 'text-sm',
	caption: 'text-xs text-muted-foreground',
	label: 'text-sm font-medium leading-none',
	mono: 'font-mono text-sm',
	reading: 'font-reading max-w-[var(--reading-measure)] leading-[var(--reading-leading)]',
	error: 'text-xs text-destructive',
	success: 'text-xs text-success'
} as const;

// ── Density (compact default; shell may set data-density="comfortable") ──────
// Control sizing reads the density tokens, so a single shell attribute relaxes
// every control at once without touching component code.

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

// ── Shadows ─────────────────────────────────────────────────────────────────

export const shadow = {
	card: 'shadow-[var(--card-shadow)]',
	cardHover: 'shadow-[var(--card-shadow-hover)]',
	popover: 'shadow-lg',
	subtle: 'shadow-sm'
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

// ── Borders ─────────────────────────────────────────────────────────────────

export const border = {
	base: 'border border-border',
	subtle: 'border border-border/50',
	none: 'border-0',
	focus: 'ring-2 ring-ring ring-offset-2'
} as const;

// ── Composite helpers ───────────────────────────────────────────────────────
// Full recipes. Import these in Card, Panel, etc.

export const cardBase = `${surface.card} ${border.base} ${radius.xl} ${shadow.card} transition-shadow duration-200`;

export const cardHoverable = `${cardBase} hover:shadow-[var(--card-shadow-hover)]`;
