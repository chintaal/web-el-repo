import { apiClient } from '$lib/api/client';
import type { PageLoad } from './$types';

export const ssr = false;

export const load: PageLoad = async () => {
	const projects = await apiClient.listTtProjects();
	return { projects };
};
