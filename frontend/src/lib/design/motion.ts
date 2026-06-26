/**
 * Motion & accessibility utilities — canonical import for timing, entrance,
 * and focus rings. CSS custom properties live in routes/layout.css; Tailwind
 * class strings mirror them here for Svelte components.
 *
 * Prefer importing from '$lib/design/motion' over duplicating duration or
 * easing strings. Re-exports $lib/styles/effects for backward compatibility.
 */

export { transition, hover, press, enter, focus } from '$lib/styles/effects';

/** CSS custom property names — use in inline styles or JS transitions */
export const duration = {
	fast: 'var(--duration-fast)',
	base: 'var(--duration-base)',
	slow: 'var(--duration-slow)'
} as const;

export const easing = {
	out: 'var(--ease-out)',
	inOut: 'var(--ease-in-out)',
	spring: 'var(--ease-spring)'
} as const;

/** layout.css animation utility class names */
export const animation = {
	pageEnter: 'animate-in',
	fade: 'animate-fade',
	scale: 'animate-scale',
	slideLeft: 'animate-left',
	shimmer: 'shimmer'
} as const;

/**
 * Focus rings aligned with the global :focus-visible rule in layout.css.
 * Use on custom interactive surfaces (cards, list rows, icon buttons).
 */
export const a11y = {
	focusRing:
		'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
	focusRingInset:
		'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring/60',
	skipLink: 'skip-link'
} as const;

/** Tab strip keyboard pattern — pair with role="tablist" / role="tab". */
export const tabList =
	'[role="tab"]:focus-visible:outline-none [role="tab"]:focus-visible:ring-2 [role="tab"]:focus-visible:ring-ring [role="tab"]:focus-visible:ring-offset-2';

export function prefersReducedMotion(): boolean {
	if (typeof window === 'undefined') return false;
	return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** Move focus between tab buttons with ArrowLeft / ArrowRight. */
export function handleTabKeydown(e: KeyboardEvent, tabs: readonly string[], active: string, setActive: (t: string) => void) {
	if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
	e.preventDefault();
	const i = tabs.indexOf(active);
	if (i === -1) return;
	const next = e.key === 'ArrowRight' ? (i + 1) % tabs.length : (i - 1 + tabs.length) % tabs.length;
	setActive(tabs[next]!);
	const el = (e.currentTarget as HTMLElement).parentElement?.querySelector(
		`[role="tab"][data-tab="${tabs[next]}"]`
	) as HTMLButtonElement | null;
	el?.focus();
}
