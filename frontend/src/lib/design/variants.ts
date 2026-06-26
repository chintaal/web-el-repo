/**
 * COMPONENT VARIANTS
 *
 * Class-string recipes for reusable component personalities.
 * UI primitives in lib/components/ui/ use tailwind-variants internally;
 * this file is the plain-string mirror for domain components and agents.
 *
 * RULE: Domain components never invent visual language. They read from here.
 */

import { motion } from './tokens.js';

const motionBase = `transition-motion ${motion.durationNormal} ${motion.easeOut}`;

// ── Button ──────────────────────────────────────────────────────────────────

export const button = {
	base: [
		'inline-flex shrink-0 items-center justify-center gap-2',
		'rounded-lg text-sm font-medium whitespace-nowrap',
		motionBase,
		'outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50',
		'active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50',
		"[&_svg]:pointer-events-none [&_svg:not([class*='size-'])]:size-4"
	].join(' '),
	variants: {
		primary:
			'h-9 px-4 py-2 bg-primary text-primary-foreground hover:bg-primary/90 shadow-[var(--elevation-raised-shadow)]',
		destructive:
			'h-9 px-4 py-2 bg-destructive text-white hover:bg-destructive/90 shadow-[var(--elevation-flat-shadow)]',
		outline:
			'h-9 px-4 py-2 border border-border/60 bg-background hover:bg-accent hover:text-accent-foreground',
		secondary:
			'h-9 px-4 py-2 bg-secondary text-secondary-foreground hover:bg-secondary/80',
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
		primary: 'bg-primary/10 text-primary',
		success: 'bg-success/10 text-success',
		destructive: 'bg-destructive/10 text-destructive',
		warning: 'bg-warning/15 text-warning-foreground',
		muted: 'bg-muted text-muted-foreground',
		outline: 'border border-border/60 text-foreground bg-transparent'
	}
} as const;

// ── Input ───────────────────────────────────────────────────────────────────

export const input = {
	base: [
		'w-full rounded-lg border border-input bg-background px-3 py-2',
		'text-sm placeholder:text-muted-foreground',
		motionBase,
		'focus-visible:outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50',
		'disabled:cursor-not-allowed disabled:opacity-50'
	].join(' '),
	sm: 'h-7 px-2.5 py-1 text-xs rounded-md',
	md: 'h-9'
} as const;

// ── Panel ───────────────────────────────────────────────────────────────────

export const panel = {
	subtle: 'rounded-xl bg-muted/50 p-4',
	raised:
		'rounded-xl bg-[var(--elevation-raised-bg)] shadow-[var(--elevation-raised-shadow)] backdrop-blur-[var(--elevation-raised-blur)] p-4',
	floating:
		'rounded-xl bg-[var(--elevation-floating-bg)] shadow-[var(--elevation-floating-shadow)] backdrop-blur-[var(--elevation-floating-blur)] p-4',
	dark: 'rounded-xl bg-card text-card-foreground p-4',
	info: 'rounded-lg bg-info/8 text-sm text-foreground p-3',
	warning: 'rounded-lg bg-warning/10 text-sm text-foreground p-3',
	success: 'rounded-lg bg-success/10 text-sm text-foreground p-3'
} as const;

// ── Step / Pipeline ─────────────────────────────────────────────────────────

export const step = {
	active: 'bg-primary text-primary-foreground shadow-[var(--elevation-raised-shadow)]',
	completed: 'bg-success/15 text-success',
	pending: 'bg-muted text-muted-foreground',
	error: 'bg-destructive/10 text-destructive'
} as const;
