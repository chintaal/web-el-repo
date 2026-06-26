import type { PreviewMemoryEntry } from '$lib/tb/stores/bookWorkspace';

export interface SectionRenderCache extends PreviewMemoryEntry {
	pageHeights: Record<number, number>;
	lastVisiblePage: number | null;
	updatedAt: number;
}

const MAX_SCOPE_CACHE = 12;
const sectionCache = new Map<string, SectionRenderCache>();
const prefetchedUrls = new Set<string>();

function pruneScopeCache() {
	if (sectionCache.size <= MAX_SCOPE_CACHE) return;
	const oldestEntries = [...sectionCache.entries()].sort(
		(a, b) => a[1].updatedAt - b[1].updatedAt
	);
	for (const [key] of oldestEntries.slice(0, sectionCache.size - MAX_SCOPE_CACHE)) {
		sectionCache.delete(key);
	}
}

export function getSectionRenderCache(scopeKey: string): SectionRenderCache | null {
	return sectionCache.get(scopeKey) ?? null;
}

export function setSectionRenderCache(
	scopeKey: string,
	update: Partial<SectionRenderCache>
): SectionRenderCache {
	const current =
		sectionCache.get(scopeKey) ?? {
			scrollTop: 0,
			pageNumber: null,
			pageHeights: {},
			lastVisiblePage: null,
			updatedAt: 0
		};

	const next: SectionRenderCache = {
		...current,
		...update,
		pageHeights: update.pageHeights
			? { ...current.pageHeights, ...update.pageHeights }
			: current.pageHeights,
		updatedAt: Date.now()
	};

	sectionCache.set(scopeKey, next);
	pruneScopeCache();
	return next;
}

export function prefetchPageImages(urls: string[]) {
	if (typeof window === 'undefined' || typeof Image === 'undefined') return;
	const uniqueUrls = urls.filter((url) => url && !prefetchedUrls.has(url));
	if (uniqueUrls.length === 0) return;

	const schedule = () => {
		for (const url of uniqueUrls) {
			prefetchedUrls.add(url);
			const image = new Image();
			image.decoding = 'async';
			image.src = url;
		}
	};

	const windowWithIdle = window as Window & {
		requestIdleCallback?: (callback: () => void, options?: { timeout: number }) => number;
	};
	if (windowWithIdle.requestIdleCallback) {
		windowWithIdle.requestIdleCallback(schedule, { timeout: 400 });
		return;
	}

	window.setTimeout(schedule, 0);
}
