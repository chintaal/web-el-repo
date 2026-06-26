/**
 * Plan / Subscription Store
 * ==========================
 * Stub plan store that tracks the current user's subscription tier.
 *
 * Currently driven by the VITE_PLAN_OVERRIDE env var for testing (e.g.
 * VITE_PLAN_OVERRIDE=pro). In production this will be replaced by a real
 * backend call once billing is integrated.
 *
 * TODO: replace stub with a real API call once billing/plan endpoint exists.
 *       Endpoint shape: GET /core/me/plan → { plan: 'free' | 'pro' }
 *
 * Usage:
 *   import { plan, isPro } from '$lib/stores/plan';
 *   $: canExportAnki = $isPro;
 */

import { readable, derived } from 'svelte/store';

export type PlanTier = 'free' | 'pro';

/**
 * Current plan tier. Reads VITE_PLAN_OVERRIDE at module load for dev overrides;
 * defaults to 'free'.
 */
export const plan = readable<PlanTier>(
	(import.meta.env.VITE_PLAN_OVERRIDE as PlanTier | undefined) ?? 'free'
);

/** Convenience derived: true when the user is on the Pro plan. */
export const isPro = derived(plan, ($p) => $p === 'pro');
