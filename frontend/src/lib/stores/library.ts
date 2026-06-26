import { writable, derived, get } from 'svelte/store';
import type { Area, Topic, TopicBrief } from '$lib/api/client';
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

/** How long cached areas stay fresh before a background revalidation. */
const AREAS_STALE_MS = 60_000;

let _areasLoadInFlight: Promise<void> | null = null;
let _areasLastFetchedAt: number | null = null;
let _areasFetchGen = 0;

function markAreasStoreSynced() {
	_areasLastFetchedAt = Date.now();
}

function bumpAreasFetchGeneration() {
	_areasFetchGen += 1;
	_areasLoadInFlight = null;
}

async function fetchAreas(showLoading: boolean, gen: number): Promise<void> {
	if (showLoading) libraryLoading.set(true);
	try {
		const list = await apiClient.listAreas();
		if (gen !== _areasFetchGen) return;
		areas.set(list);
		markAreasStoreSynced();
	} catch (err) {
		console.error('Failed to load areas:', err);
	} finally {
		if (showLoading) libraryLoading.set(false);
	}
}

export interface LoadAreasOptions {
	/** Bypass fresh cache and await a full reload (use after mutations). */
	force?: boolean;
}

/**
 * Fetch and cache all areas used by the library sidebar and views.
 *
 * In-flight requests are deduplicated. When cached data exists, callers get
 * stale-while-revalidate behavior: fresh cache is served immediately with no
 * network call; stale cache is served immediately while a silent background
 * refresh runs.
 */
export async function loadAreas(options?: LoadAreasOptions): Promise<void> {
	const force = options?.force ?? false;
	const hasCache = _areasLastFetchedAt !== null;
	const isFresh =
		hasCache && !force && Date.now() - _areasLastFetchedAt! < AREAS_STALE_MS;

	if (isFresh) {
		return;
	}

	if (_areasLoadInFlight) {
		return _areasLoadInFlight;
	}

	const showLoading = !hasCache;
	const gen = _areasFetchGen;

	if (hasCache && !force) {
		_areasLoadInFlight = fetchAreas(false, gen).finally(() => {
			_areasLoadInFlight = null;
		});
		return;
	}

	_areasLoadInFlight = fetchAreas(showLoading, gen).finally(() => {
		_areasLoadInFlight = null;
	});
	return _areasLoadInFlight;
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

// ── Optimistic sidebar mutations ─────────────────────────────────────────────
// Apply store updates immediately, reconcile with API response on success,
// roll back to a snapshot on failure.

let tempIdSeq = 0;

function nextTempId(): number {
	tempIdSeq += 1;
	return -tempIdSeq;
}

function cloneAreas(list: Area[]): Area[] {
	return list.map((a) => ({
		...a,
		topics: a.topics ? a.topics.map((t) => ({ ...t })) : []
	}));
}

function topicToBrief(topic: Topic): TopicBrief {
	return {
		id: topic.id,
		name: topic.name,
		icon: topic.icon,
		color: topic.color,
		sort_order: topic.sort_order,
		book_count: topic.books?.length ?? 0
	};
}

function replaceExpandedId(oldId: number, newId: number) {
	sidebarExpandedAreas.update((s) => {
		if (!s.has(oldId)) return s;
		const next = new Set(s);
		next.delete(oldId);
		next.add(newId);
		return next;
	});
}

/** Optimistically create an area; returns the server area on success. */
export async function optimisticCreateArea(name: string): Promise<Area> {
	bumpAreasFetchGeneration();
	const tempId = nextTempId();
	const snapshot = cloneAreas(get(areas));
	const optimistic: Area = {
		id: tempId,
		name,
		sort_order: get(areas).length,
		created_at: new Date().toISOString(),
		topics: []
	};

	areas.update((list) => [...list, optimistic]);
	sidebarExpandedAreas.update((s) => {
		s.add(tempId);
		return new Set(s);
	});

	try {
		const created = await apiClient.createArea({ name });
		areas.update((list) =>
			list.map((a) => (a.id === tempId ? { ...created, topics: created.topics ?? [] } : a))
		);
		replaceExpandedId(tempId, created.id);
		markAreasStoreSynced();
		return created;
	} catch (err) {
		areas.set(snapshot);
		sidebarExpandedAreas.update((s) => {
			s.delete(tempId);
			return new Set(s);
		});
		throw err;
	}
}

/** Optimistically create a topic within an area. */
export async function optimisticCreateTopic(areaId: number, name: string): Promise<Topic> {
	bumpAreasFetchGeneration();
	const tempId = nextTempId();
	const snapshot = cloneAreas(get(areas));
	const optimistic: TopicBrief = {
		id: tempId,
		name,
		sort_order: 0,
		book_count: 0
	};

	areas.update((list) =>
		list.map((a) =>
			a.id === areaId ? { ...a, topics: [...(a.topics ?? []), optimistic] } : a
		)
	);
	sidebarExpandedAreas.update((s) => {
		s.add(areaId);
		return new Set(s);
	});

	try {
		const created = await apiClient.createTopic({ area_id: areaId, name });
		areas.update((list) =>
			list.map((a) =>
				a.id === areaId
					? {
							...a,
							topics: (a.topics ?? []).map((t) => (t.id === tempId ? topicToBrief(created) : t))
						}
					: a
			)
		);
		markAreasStoreSynced();
		return created;
	} catch (err) {
		areas.set(snapshot);
		throw err;
	}
}

/** Optimistically rename an area. */
export async function optimisticRenameArea(areaId: number, name: string): Promise<void> {
	bumpAreasFetchGeneration();
	const snapshot = cloneAreas(get(areas));
	areas.update((list) => list.map((a) => (a.id === areaId ? { ...a, name } : a)));

	try {
		const updated = await apiClient.updateArea(areaId, { name });
		areas.update((list) =>
			list.map((a) => (a.id === areaId ? { ...a, ...updated, topics: a.topics } : a))
		);
		markAreasStoreSynced();
	} catch (err) {
		areas.set(snapshot);
		throw err;
	}
}

/** Optimistically rename a topic. */
export async function optimisticRenameTopic(topicId: number, name: string): Promise<void> {
	bumpAreasFetchGeneration();
	const snapshot = cloneAreas(get(areas));
	areas.update((list) =>
		list.map((a) => ({
			...a,
			topics: (a.topics ?? []).map((t) => (t.id === topicId ? { ...t, name } : t))
		}))
	);

	try {
		const updated = await apiClient.updateTopic(topicId, { name });
		areas.update((list) =>
			list.map((a) => ({
				...a,
				topics: (a.topics ?? []).map((t) => (t.id === topicId ? { ...t, ...topicToBrief(updated) } : t))
			}))
		);
		if (get(currentTopicId) === topicId) {
			currentTopic.update((t) => (t ? { ...t, ...updated } : t));
		}
		markAreasStoreSynced();
	} catch (err) {
		areas.set(snapshot);
		throw err;
	}
}

/** Optimistically delete an area. */
export async function optimisticDeleteArea(areaId: number): Promise<void> {
	bumpAreasFetchGeneration();
	const snapshot = cloneAreas(get(areas));
	const wasCurrentArea = get(currentAreaId) === areaId;
	const prevAreaId = get(currentAreaId);
	const prevTopicId = get(currentTopicId);

	areas.update((list) => list.filter((a) => a.id !== areaId));
	if (wasCurrentArea) {
		currentAreaId.set(null);
		currentTopicId.set(null);
	}
	sidebarExpandedAreas.update((s) => {
		s.delete(areaId);
		return new Set(s);
	});

	try {
		await apiClient.deleteArea(areaId);
		markAreasStoreSynced();
	} catch (err) {
		areas.set(snapshot);
		if (wasCurrentArea) {
			currentAreaId.set(prevAreaId);
			currentTopicId.set(prevTopicId);
		}
		sidebarExpandedAreas.update((s) => {
			s.add(areaId);
			return new Set(s);
		});
		throw err;
	}
}

/** Optimistically delete a topic. */
export async function optimisticDeleteTopic(topicId: number): Promise<void> {
	bumpAreasFetchGeneration();
	const snapshot = cloneAreas(get(areas));
	const wasCurrentTopic = get(currentTopicId) === topicId;
	const prevTopicId = get(currentTopicId);

	areas.update((list) =>
		list.map((a) => ({
			...a,
			topics: (a.topics ?? []).filter((t) => t.id !== topicId)
		}))
	);
	if (wasCurrentTopic) {
		currentTopicId.set(null);
		currentTopic.set(null);
	}

	try {
		await apiClient.deleteTopic(topicId);
		markAreasStoreSynced();
	} catch (err) {
		areas.set(snapshot);
		if (wasCurrentTopic) {
			currentTopicId.set(prevTopicId);
		}
		throw err;
	}
}

/** Optimistically move a topic to another area. */
export async function optimisticMoveTopic(topicId: number, targetAreaId: number): Promise<void> {
	bumpAreasFetchGeneration();
	const snapshot = cloneAreas(get(areas));
	let movedTopic: TopicBrief | null = null;

	areas.update((list) => {
		const without = list.map((a) => {
			const topics = a.topics ?? [];
			const found = topics.find((t) => t.id === topicId);
			if (found) movedTopic = { ...found };
			return { ...a, topics: topics.filter((t) => t.id !== topicId) };
		});
		if (!movedTopic) return without;
		return without.map((a) =>
			a.id === targetAreaId ? { ...a, topics: [...(a.topics ?? []), movedTopic!] } : a
		);
	});

	sidebarExpandedAreas.update((s) => {
		s.add(targetAreaId);
		return new Set(s);
	});

	try {
		const updated = await apiClient.moveTopic(topicId, targetAreaId);
		areas.update((list) =>
			list.map((a) =>
				a.id === targetAreaId
					? {
							...a,
							topics: (a.topics ?? []).map((t) => (t.id === topicId ? topicToBrief(updated) : t))
						}
					: a
			)
		);
		markAreasStoreSynced();
	} catch (err) {
		areas.set(snapshot);
		throw err;
	}
}

/** Optimistically reorder areas by id list. */
export async function optimisticReorderAreas(orderedIds: number[]): Promise<void> {
	bumpAreasFetchGeneration();
	const snapshot = cloneAreas(get(areas));

	areas.update((list) => {
		const byId = new Map(list.map((a) => [a.id, a]));
		return orderedIds
			.map((id, i) => {
				const area = byId.get(id);
				return area ? { ...area, sort_order: i } : null;
			})
			.filter((a): a is Area => a !== null);
	});

	try {
		await apiClient.reorderAreas(orderedIds);
		markAreasStoreSynced();
	} catch (err) {
		areas.set(snapshot);
		throw err;
	}
}
