/**
 * COMPONENT VARIANTS
 *
 * Class-string recipes for reusable component personalities.
 *
 * The Button/Badge/Input in lib/components/ui/ use tailwind-variants (tv())
 * internally for full type safety. This file captures the same design language
 * as plain strings for:
 *   - Domain components needing ad-hoc button/badge/panel styling
 *   - AI-assisted development (all recipes visible in one place)
 *
 * RULE: Domain components never invent visual language. They read from here.
 */

// ── Button ──────────────────────────────────────────────────────────────────

export const button = {
	base: [
		'inline-flex shrink-0 items-center justify-center gap-2',
		'rounded-lg text-sm font-medium whitespace-nowrap',
		'transition-all duration-150 outline-none',
		'focus-visible:ring-[3px] focus-visible:ring-ring/50',
		'active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50',
		"[&_svg]:pointer-events-none [&_svg:not([class*='size-'])]:size-4"
	].join(' '),
	variants: {
		primary: 'h-9 px-4 py-2 bg-primary text-primary-foreground hover:bg-primary/90 shadow-sm',
		destructive: 'h-9 px-4 py-2 bg-destructive text-white hover:bg-destructive/90 shadow-xs',
		outline:
			'h-9 px-4 py-2 border border-border bg-background hover:bg-accent hover:text-accent-foreground shadow-xs',
		secondary:
			'h-9 px-4 py-2 bg-secondary text-secondary-foreground hover:bg-secondary/80 shadow-xs',
		ghost: 'h-9 px-4 py-2 hover:bg-accent hover:text-accent-foreground',
		link: 'text-primary underline-offset-4 hover:underline p-0 h-auto',
		icon: 'size-9 rounded-lg hover:bg-accent hover:text-accent-foreground',
		iconSm: 'size-8 rounded-md hover:bg-accent hover:text-accent-foreground'
	}
} as const;

// ── Badge ───────────────────────────────────────────────────────────────────

export const badge = {
	base: 'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium',
	variants: {
		default: 'bg-secondary text-secondary-foreground',
		primary: 'bg-primary/10 text-primary border border-primary/20',
		success: 'bg-success/10 text-success border border-success/20',
		destructive: 'bg-destructive/10 text-destructive border border-destructive/20',
		warning: 'bg-warning/15 text-warning-foreground border border-warning/25',
		muted: 'bg-muted text-muted-foreground',
		outline: 'border border-border text-foreground bg-transparent'
	}
} as const;

// ── Input ───────────────────────────────────────────────────────────────────

export const input = {
	base: [
		'w-full rounded-lg border border-input bg-background px-3 py-2',
		'text-sm placeholder:text-muted-foreground',
		'focus-visible:outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50',
		'disabled:cursor-not-allowed disabled:opacity-50 transition-all duration-150'
	].join(' '),
	sm: 'h-7 px-2.5 py-1 text-xs rounded-md',
	md: 'h-9'
} as const;

// ── Panel ───────────────────────────────────────────────────────────────────

export const panel = {
	subtle: 'rounded-xl bg-muted/50 p-4',
	raised: 'rounded-xl border border-border bg-card p-4',
	dark: 'rounded-xl bg-card text-card-foreground p-4',
	info: 'rounded-lg bg-info/8 border border-info/20 text-sm text-foreground p-3',
	warning: 'rounded-lg bg-warning/10 border border-warning/25 text-sm text-foreground p-3',
	success: 'rounded-lg bg-success/10 border border-success/20 text-sm text-foreground p-3'
} as const;

// ── Step / Pipeline ─────────────────────────────────────────────────────────

export const step = {
	active: 'bg-primary text-primary-foreground shadow-sm',
	completed: 'bg-success/15 text-success',
	pending: 'bg-muted text-muted-foreground',
	error: 'bg-destructive/10 text-destructive'
} as const;
