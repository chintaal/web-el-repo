import { apiClient, APIClient } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

/**
 * Preload book/cut data for the PDF cutter and parse optional deep-link params.
 *
 * Query params let other workflows open cutter at a specific context:
 * - `page`: starting page number
 * - `chapter`: label shown in the UI
 */
export const load: PageServerLoad = async ({ params, url, request }) => {
	const bookId = parseInt(params.id, 10);
	const startPage = url.searchParams.get('page')
		? parseInt(url.searchParams.get('page')!, 10)
		: null;
	const chapterTitle = url.searchParams.get('chapter') || null;
	const authHeader = request.headers.get('authorization');

	if (env.PRIVATE_API_URL && !authHeader) {
		return {
			book: null,
			cuts: [],
			bookId,
			startPage,
			chapterTitle,
			clientHydrate: true
		};
	}

	const client = env.PRIVATE_API_URL
		? new APIClient(env.PRIVATE_API_URL, () => {
			const raw = authHeader ?? '';
			return raw.startsWith('Bearer ') ? raw.slice(7) : null;
		})
		: apiClient;

	const [book, cuts] = await Promise.all([
		client.getBook(bookId),
		client.listCuts(bookId)
	]);

	return {
		book,
		cuts,
		bookId,
		startPage,
		chapterTitle
	};
};
