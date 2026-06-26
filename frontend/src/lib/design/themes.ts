/**
 * THEME ZONES & PAGE THEMES
 *
 * Apple HIG-inspired restraint: one unified canvas across most of the app.
 * Zone differentiation is intentionally subtle — whisper tints on --zone-*-bg,
 * not competing background colors. Visual hierarchy comes from elevation,
 * blur, and whitespace (see tokens.elevation*).
 *
 * When zones feel "the same", that is by design. Use elevation tokens to
 * separate chrome from content; use data-accent on the shell for subject color.
 *
 * Usage:
 *   <div class={zone.workspace} data-zone="workspace">
 *     …
 *   </div>
 */

import { elevationRecipe } from './tokens.js';

// ── Zone canvases ───────────────────────────────────────────────────────────
// Each resolves to a CSS var with a ~0.3–0.8% OKLch delta from --background.

export const zone = {
	/** Default: library, settings, browsing */
	default: 'bg-[var(--zone-default-bg)] text-foreground',
	/** Focused work: PDF cutter, annotation — barely cooler canvas */
	workspace: 'bg-[var(--zone-workspace-bg)] text-foreground',
	/** Analytics / data — slightly muted, recedes behind charts */
	analytics: 'bg-[var(--zone-analytics-bg)] text-foreground',
	/** AI / ML output — soft gradient seam, only zone with explicit gradient */
	ai: 'bg-[var(--zone-ai-bg)] text-foreground',
	/** High-contrast review — elevated card surface, not a different hue */
	review: 'bg-[var(--zone-review-bg)] text-foreground'
} as const;

export type Zone = keyof typeof zone;

// ── Page themes ─────────────────────────────────────────────────────────────
// Headers use elevation + blur instead of flat bg-card. Bodies inherit zone canvas.

const headerChrome = `${elevationRecipe.raised} border-b border-border/40`;
const headerFlat = `${elevationRecipe.flat} border-b border-border/40`;
const headerFloating = `${elevationRecipe.floating} border-b border-border/30`;

export const pageTheme = {
	library: {
		header: headerChrome,
		body: 'bg-[var(--zone-default-bg)]'
	},
	workspace: {
		header: headerFlat,
		body: 'bg-[var(--zone-workspace-bg)]'
	},
	cutter: {
		/** Full-bleed tool: header stays flat so canvas feels edge-to-edge */
		header: headerFlat,
		body: 'bg-[var(--zone-workspace-bg)]'
	},
	ankify: {
		header: headerFloating,
		body: 'bg-[var(--zone-default-bg)]'
	},
	analytics: {
		header: headerChrome,
		body: 'bg-[var(--zone-analytics-bg)]'
	},
	ai: {
		header: headerFloating,
		body: 'bg-[var(--zone-ai-bg)]'
	},
	review: {
		header: headerChrome,
		body: 'bg-[var(--zone-review-bg)]'
	}
} as const;

export type PageTheme = keyof typeof pageTheme;
