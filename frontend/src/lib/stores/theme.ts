/**
 * Theme Store
 * ===========
 * Manages the application's light/dark color theme.
 *
 * Theme state is driven by the `mode-watcher` library, which persists
 * the user's choice in localStorage and applies a `dark` class to the
 * `<html>` element. This store acts as a reactive facade over that library
 * so Svelte components can subscribe to theme changes as a store.
 *
 * A MutationObserver watches for class changes on `<html>` so the store
 * always reflects the true DOM state even when `mode-watcher` changes it
 * outside of Svelte's reactive graph.
 *
 * Related files:
 *   - frontend/src/app.css        — defines CSS variables for light/dark themes
 *   - frontend/src/routes/+layout.svelte — mounts the ModeWatcher component
 *   - shadcn-svelte UI components  — read the `dark` class via Tailwind
 */
import { writable } from 'svelte/store';
import { browser } from '$app/environment';
import { toggleMode, setMode, resetMode } from 'mode-watcher';

export type Theme = 'light' | 'dark';

/** Resolve theme from the document root class managed by mode-watcher. */
function getCurrentTheme(): Theme {
	if (!browser) return 'light';
	return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
}

const { subscribe, set } = writable<Theme>(getCurrentTheme());

// Sync store when DOM changes (e.g. ModeWatcher or system preference)
if (browser) {
	const observer = new MutationObserver(() => set(getCurrentTheme()));
	observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
	// Initial sync
	set(getCurrentTheme());
}

/**
 * Theme store facade used across the app.
 *
 * We read back from the DOM after each mode-watcher operation so Svelte state
 * always reflects the canonical class currently applied to <html>.
 */
export const theme = {
	subscribe,
	toggle() {
		toggleMode();
		if (browser) set(getCurrentTheme());
	},
	set(value: Theme) {
		setMode(value);
		if (browser) set(getCurrentTheme());
	},
	system() {
		resetMode();
		if (browser) set(getCurrentTheme());
	}
};
