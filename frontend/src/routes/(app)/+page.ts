import { browser } from '$app/environment';
import { apiClient } from '$lib/api/client';
import type { Area, Book } from '$lib/api/client';
import type { PageLoad } from './$types';

export const load: PageLoad = async () => {
	if (!browser) {
		return {
			areas: [] as Area[],
			unassignedCount: 0,
			todayMinutes: null as number | null,
			loaded: false
		};
	}

	const today = new Date().toISOString().slice(0, 10);

	const [areasResult, booksResult, todayResult] = await Promise.allSettled([
		apiClient.listAreas(),
		apiClient.listBooks(),
		apiClient.getTtTimeByDay({ startDate: today, endDate: today })
	]);

	const areas = areasResult.status === 'fulfilled' ? areasResult.value : [];
	const unassignedCount =
		booksResult.status === 'fulfilled'
			? booksResult.value.filter((b: Book) => !b.topic_id).length
			: 0;
	const todayMinutes =
		todayResult.status === 'fulfilled'
			? todayResult.value.reduce((sum, d) => sum + d.total_duration_minutes, 0)
			: null;

	return { areas, unassignedCount, todayMinutes, loaded: true };
};
