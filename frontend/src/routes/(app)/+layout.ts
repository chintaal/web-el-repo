import { browser } from '$app/environment';
import { get } from 'svelte/store';
import type { Area } from '$lib/api/client';
import { areas, loadAreas } from '$lib/stores/library';
import type { LayoutLoad } from './$types';

/** Prefetch library areas for TreeSidebar before the shell paints. */
export const load: LayoutLoad = async () => {
	if (!browser) {
		return { areas: [] as Area[] };
	}

	await loadAreas();
	return { areas: get(areas) };
};
