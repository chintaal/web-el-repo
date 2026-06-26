import { writable, derived } from 'svelte/store';
import type { Area, Topic } from '$lib/api/client';
import { apiClient } from '$lib/api/client';

/**
 * Library-level UI state shared across area/topic pages.
 *
 * Kept in a dedicated store so sidebars and content panes stay in sync
 * when users navigate between routes.
 */
export const areas = writable<Area[]>([]);
export const currentAreaId = writable<number | null>(null);
export const currentTopicId = writable<number | null>(null);
export const currentTopic = writable<Topic | null>(null);
export const libraryLoading = writable(false);
export const sidebarCollapsed = writable(false);
/** Expanded area ids in the left navigation tree. */
export const sidebarExpandedAreas = writable<Set<number>>(new Set());

/** Convenience projection of the selected area id into the full area object. */
export const currentArea = derived([areas, currentAreaId], ([$areas, $id]) => {
	if ($id === null) return null;
	return $areas.find((a) => a.id === $id) ?? null;
});

/** Fetch and cache all areas used by the library sidebar and views. */
export async function loadAreas() {
	libraryLoading.set(true);
	try {
		const list = await apiClient.listAreas();
		areas.set(list);
	} catch (err) {
		console.error('Failed to load areas:', err);
	} finally {
		libraryLoading.set(false);
	}
}

/** Fetch and cache a single topic for detail/workspace pages. */
export async function loadTopic(topicId: number) {
	try {
		const topic = await apiClient.getTopic(topicId);
		currentTopic.set(topic);
		return topic;
	} catch (err) {
		console.error('Failed to load topic:', err);
		return null;
	}
}

/** Toggle a single area's expanded/collapsed state in the tree sidebar. */
export function toggleSidebarArea(areaId: number) {
	sidebarExpandedAreas.update((set) => {
		const next = new Set(set);
		if (next.has(areaId)) {
			next.delete(areaId);
		} else {
			next.add(areaId);
		}
		return next;
	});
}
