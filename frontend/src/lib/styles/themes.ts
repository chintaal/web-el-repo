/**
 * THEME ZONES
 *
 * Product zone mood overrides.
 * Wrap a route's root element with one of these to give the whole
 * section a distinct visual personality without touching individual components.
 *
 * Usage:
 *   <div class={zone.workspace}>
 *     <!-- all content in this div inherits the workspace feel -->
 *   </div>
 *
 * These are page-level wrappers only. Don't use inside components.
 */

export const zone = {
	/** Default: library, settings, browsing */
	default: 'bg-background text-foreground',
	/** Focused work: PDF cutter, auto-cutter, annotation tools */
	workspace: 'bg-background text-foreground',
	/** Analytics / data views */
	analytics: 'bg-background text-foreground',
	/** AI / ML output panels */
	ai: 'bg-gradient-to-br from-background to-card text-foreground',
	/** High-contrast review panels */
	review: 'bg-card text-foreground'
} as const;

/**
 * PAGE THEMES
 *
 * Fine-grained per-page theme overrides for the header and key containers.
 * When a route needs a distinct identity beyond the zone, use these.
 */
export const pageTheme = {
	library: { header: 'bg-card border-border', body: 'bg-background' },
	workspace: { header: 'bg-card border-border', body: 'bg-background' },
	cutter: { header: 'bg-background border-border', body: 'bg-background' },
	ankify: { header: 'bg-card border-border', body: 'bg-background' }
} as const;
