/**
 * Centralized keyboard shortcut registry for the Ankify workspace.
 *
 * All shortcuts are registered here and dispatched from a single keydown handler
 * in +page.svelte. This prevents duplicate listeners, ensures consistent priority,
 * and enables the command palette to enumerate all available actions.
 */

export interface ShortcutAction {
	/** Unique key (used as command ID). */
	id: string;
	/** Human-readable label shown in command palette. */
	label: string;
	/** Category for grouping in command palette. */
	category: 'cut' | 'edit' | 'view' | 'navigate' | 'export';
	/** Keyboard shortcut display string (e.g. "⌘K"). */
	shortcutDisplay?: string;
	/** Execute the action. */
	handler: () => void;
	/** Condition: only fires when this returns true. */
	enabled?: () => boolean;
}

export interface ShortcutBinding {
	/** Shortcut ID this binding triggers. */
	actionId: string;
	/** Whether Cmd (Mac) / Ctrl (Win/Linux) is required. */
	meta?: boolean;
	/** Whether Shift is required. */
	shift?: boolean;
	/** Whether Alt is required. */
	alt?: boolean;
	/** event.key value to match (case-insensitive). */
	key: string;
}

const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.userAgent);
const META_LABEL = isMac ? '⌘' : 'Ctrl+';

/** Format a binding for display. */
export function formatShortcut(binding: ShortcutBinding): string {
	const parts: string[] = [];
	if (binding.meta) parts.push(META_LABEL);
	if (binding.shift) parts.push(isMac ? '⇧' : 'Shift+');
	if (binding.alt) parts.push(isMac ? '⌥' : 'Alt+');
	parts.push(binding.key.length === 1 ? binding.key.toUpperCase() : binding.key);
	return parts.join('');
}

export function createShortcutRegistry() {
	const actions = new Map<string, ShortcutAction>();
	const bindings: ShortcutBinding[] = [];

	return {
		/** Register an action (idempotent). */
		register(action: ShortcutAction) {
			actions.set(action.id, action);
		},

		/** Bind a keyboard combo to an action ID. */
		bind(binding: ShortcutBinding) {
			// Remove any existing binding for the same combo
			const idx = bindings.findIndex(
				(b) =>
					b.key.toLowerCase() === binding.key.toLowerCase() &&
					!!b.meta === !!binding.meta &&
					!!b.shift === !!binding.shift &&
					!!b.alt === !!binding.alt
			);
			if (idx >= 0) bindings.splice(idx, 1);
			bindings.push(binding);
		},

		/** Register + bind in one call (convenience). */
		add(
			action: ShortcutAction,
			binding?: Omit<ShortcutBinding, 'actionId'>
		) {
			this.register(action);
			if (binding) {
				this.bind({ ...binding, actionId: action.id });
			}
		},

		/** Remove an action and all its bindings. */
		remove(actionId: string) {
			actions.delete(actionId);
			for (let i = bindings.length - 1; i >= 0; i--) {
				if (bindings[i].actionId === actionId) bindings.splice(i, 1);
			}
		},

		/** Dispatch a keydown event. Returns true if handled. */
		dispatch(event: KeyboardEvent): boolean {
			// Skip when typing in inputs
			const tag = (event.target as HTMLElement)?.tagName;
			const isInput = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';

			for (const binding of bindings) {
				const metaMatch = binding.meta
					? event.metaKey || event.ctrlKey
					: !event.metaKey && !event.ctrlKey;
				const shiftMatch = binding.shift ? event.shiftKey : !event.shiftKey;
				const altMatch = binding.alt ? event.altKey : !event.altKey;
				const keyMatch = event.key.toLowerCase() === binding.key.toLowerCase();

				if (metaMatch && shiftMatch && altMatch && keyMatch) {
					const action = actions.get(binding.actionId);
					if (!action) continue;

					// For non-meta shortcuts (single keys like q/a/e), skip when in input
					if (isInput && !binding.meta && !binding.alt) continue;

					if (action.enabled && !action.enabled()) continue;

					event.preventDefault();
					event.stopPropagation();
					action.handler();
					return true;
				}
			}
			return false;
		},

		/** Get all registered actions (for command palette). */
		getActions(): ShortcutAction[] {
			return Array.from(actions.values());
		},

		/** Get the display shortcut for an action (if bound). */
		getShortcutFor(actionId: string): string | undefined {
			const binding = bindings.find((b) => b.actionId === actionId);
			return binding ? formatShortcut(binding) : undefined;
		},

		/** Execute an action by ID directly (for command palette). */
		execute(actionId: string): boolean {
			const action = actions.get(actionId);
			if (!action) return false;
			if (action.enabled && !action.enabled()) return false;
			action.handler();
			return true;
		},
	};
}

export type ShortcutRegistry = ReturnType<typeof createShortcutRegistry>;
