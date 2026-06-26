import type { PageLoad } from './$types';
import { loadInsightFeed } from '$lib/insightbridge/feed';

export const load: PageLoad = async () => {
	try {
		const insights = await loadInsightFeed();
		return { insights, loadError: null as string | null };
	} catch (err) {
		return {
			insights: [],
			loadError: err instanceof Error ? err.message : 'Failed to load insights'
		};
	}
};
