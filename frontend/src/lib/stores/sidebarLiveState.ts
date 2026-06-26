import { writable } from 'svelte/store';

export type LiveIndicatorKind = 'pulse' | 'badge';

export interface SidebarLiveIndicator {
	kind: LiveIndicatorKind;
	/** Accessible label for screen readers and tooltips */
	label: string;
	/** Short badge text when kind is `badge` */
	badge?: string;
}

/**
 * Cross-app live indicators for the nav spine (e.g. timer running, sync in progress).
 * Stub map — wire from feature stores (TimeTunes, etc.) when backend is ready.
 */
function createSidebarLiveState() {
	const { subscribe, update, set } = writable<Record<string, SidebarLiveIndicator>>({
		timetunes: { kind: 'pulse', label: 'Timer running' }
	});

	return {
		subscribe,
		setIndicator: (key: string, indicator: SidebarLiveIndicator | null) =>
			update((state) => {
				if (!indicator) {
					const { [key]: _removed, ...rest } = state;
					return rest;
				}
				return { ...state, [key]: indicator };
			}),
		clear: () => set({})
	};
}

export const sidebarLiveState = createSidebarLiveState();
