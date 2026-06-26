/**
 * EFFECTS & MOTION
 *
 * Interaction polish — hover lifts, transitions, press effects.
 * All timing references layout.css --motion-* vars so the app shares
 * one physics vocabulary (Apple HIG: consistent, spring-weighted motion).
 *
 * Prefer `transition-motion` utility over ad-hoc transition-all.
 */

import { elevation, motion } from './tokens.js';

const motionBase = `transition-[color,background-color,opacity,transform,box-shadow] ${motion.durationNormal} ${motion.easeOut}`;

// ── Transitions ─────────────────────────────────────────────────────────────

export const transition = {
	/** 90ms — micro: icon colour, border opacity */
	fast: `transition-[color,background-color,opacity,transform,box-shadow] ${motion.durationFast} ${motion.easeOut}`,
	/** 150ms — standard: background, opacity, transform */
	base: motionBase,
	/** 220ms — emphasis: shadow lift, panel slide */
	smooth: `transition-[color,background-color,opacity,transform,box-shadow] ${motion.durationSlow} ${motion.easeSpring}`,
	/** Shadow only — card hover without layout thrash */
	shadow: `transition-[box-shadow] ${motion.durationNormal} ${motion.easeOut}`,
	/** Transform only — press / lift */
	transform: `transition-[transform] ${motion.durationFast} ${motion.easeSpring}`
} as const;

// ── Hover effects ───────────────────────────────────────────────────────────

export const hover = {
	lift: `hover:-translate-y-0.5 hover:shadow-[var(--elevation-floating-shadow)] ${transition.shadow}`,
	scale: `hover:scale-[1.02] ${transition.transform}`,
	dim: `hover:opacity-75 ${transition.fast}`,
	row: `hover:bg-accent/60 rounded-lg ${transition.fast}`,
	sidebar: `hover:bg-sidebar-accent hover:text-sidebar-accent-foreground ${transition.fast}`
} as const;

// ── Press effects ───────────────────────────────────────────────────────────

export const press = {
	sm: `active:scale-[0.98] ${transition.transform}`,
	md: `active:scale-[0.96] ${transition.transform}`
} as const;

// ── Entrance animations ─────────────────────────────────────────────────────
// tw-animate-css classes; durations align with --motion-duration-*.

export const enter = {
	fade: `animate-in fade-in ${motion.durationNormal}`,
	slideUp: `animate-in slide-in-from-bottom-4 ${motion.durationSlow}`,
	slideDown: `animate-in slide-in-from-top-2 ${motion.durationFast}`,
	zoom: `animate-in zoom-in-95 ${motion.durationNormal}`
} as const;

// ── Focus rings ─────────────────────────────────────────────────────────────

export const focus = {
	ring: 'focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:border-ring',
	inset: 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring/50'
} as const;

// ── Elevation helpers (for overlays, sheets, dialogs) ───────────────────────

export const overlay = {
	scrim: 'bg-background/60 backdrop-blur-[var(--elevation-floating-blur)]',
	sheet: `${elevation.floating} bg-[var(--elevation-floating-bg)]`,
	dialog: `${elevation.modal} bg-[var(--elevation-modal-bg)]`
} as const;
