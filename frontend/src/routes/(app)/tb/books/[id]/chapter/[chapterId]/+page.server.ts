import { apiClient, APIClient } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, parent, request }) => {
	const chapterId = parseInt(params.chapterId, 10);
	const layoutData = await parent();
	const authHeader = request.headers.get('authorization');

	if (env.PRIVATE_API_URL && !authHeader) {
		return {
			...layoutData,
			chapter: null,
			cards: [],
			chapterId,
			clientHydrate: true
		};
	}

	const client = env.PRIVATE_API_URL
		? new APIClient(env.PRIVATE_API_URL, () => {
			const raw = authHeader ?? '';
			return raw.startsWith('Bearer ') ? raw.slice(7) : null;
		})
		: apiClient;

	const [chapter, cards] = await Promise.all([
		client.getChapter(chapterId),
		client.listChapterCards(chapterId),
	]);

	return {
		...layoutData,
		chapter,
		cards,
		chapterId,
	};
};
