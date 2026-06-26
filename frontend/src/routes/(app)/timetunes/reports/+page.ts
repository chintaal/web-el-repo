import { apiClient } from '$lib/api/client';
import { dateRangeBounds } from '$lib/timetunes/dateRange';
import type { PageLoad } from './$types';

export const ssr = false;

export const load: PageLoad = async () => {
	const { start, end } = dateRangeBounds('week');
	const startIso = start.toISOString();
	const endIso = end.toISOString();

	const [projects, summary, byProject, byDay] = await Promise.all([
		apiClient.listTtProjects(),
		apiClient.getTtTimeSummary({ startDate: startIso, endDate: endIso }),
		apiClient.getTtTimeByProject({ startDate: startIso, endDate: endIso }),
		apiClient.getTtTimeByDay({ startDate: startIso, endDate: endIso })
	]);

	return {
		projects,
		totalMinutes: summary.total_duration_minutes,
		byProject,
		byDay
	};
};
