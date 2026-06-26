import { apiClient } from '$lib/api/client';
import type { PageLoad } from './$types';

/** Client-only: apiClient auth depends on browser session. */
export const ssr = false;

export const load: PageLoad = async () => {
	const [projects, tags, timeEntries] = await Promise.all([
		apiClient.listTtProjects(),
		apiClient.listTtTags(),
		apiClient.listTimeEntries({ limit: 50 })
	]);

	return { projects, tags, timeEntries };
};
