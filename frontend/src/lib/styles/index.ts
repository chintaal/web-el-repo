/**
 * Central style system — import from here.
 *
 *   import { text, surface, shadow, button, badge } from '$lib/styles';
 *   import { tokens, variants, layout, effects, themes } from '$lib/styles';
 *
 * ─── Visual governance rule ────────────────────────────────────────────────
 *   Before adding a new style, ask:
 *     → Can it come from tokens, variants, layout, effects, or themes?
 *     → If YES — use it from there.
 *     → If NO — localize it and consider whether it should be promoted later.
 *
 * ─── File size rule ─────────────────────────────────────────────────────────
 *   Each styles/ file should stay under 150 lines.
 *   When variants.ts grows painful, split: button.ts, badge.ts, panel.ts.
 *   Only then. Not before.
 *
 * ─── Domain component rule ──────────────────────────────────────────────────
 *   Files in lib/tb/ and future module folders MUST NOT invent visual language.
 *   They consume primitives (Button, Card, Badge, EmptyState) and style tokens.
 *   They never write long raw Tailwind chains for things already defined above.
 */

// Flat re-exports — most common imports
export * from './tokens';
export * from './variants';

// Namespaced re-exports — ergonomic grouping + avoids collisions (e.g. `page` from layout vs SvelteKit)
export * as tokens from './tokens';
export * as variants from './variants';
export * as layout from './layout';
export * as effects from './effects';
export * as themes from './themes';
