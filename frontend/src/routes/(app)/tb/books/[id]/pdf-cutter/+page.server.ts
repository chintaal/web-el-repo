import { apiClient, APIClient } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ parent, url, request }) => {
	const { bookId, book: parentBook, cuts: parentCuts } = await parent();
	const startPage = url.searchParams.get('page')
		? parseInt(url.searchParams.get('page')!, 10)
		: null;
	const chapterTitle = url.searchParams.get('chapter') || null;
	const authHeader = request.headers.get('authorization');

	if (env.PRIVATE_API_URL && !authHeader) {
		return {
			book:
				parentBook ??
				({
					id: bookId,
					title: 'Loading...',
					total_pages: 0
				} as any),
			cuts: parentCuts ?? [],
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
		Promise.resolve(parentBook ?? null).then((b) => b ?? client.getBook(bookId)),
		Promise.resolve(parentCuts ?? null).then((c) => (c && c.length ? c : client.listCuts(bookId)))
	]);

	return {
		book,
		cuts,
		bookId,
		startPage,
		chapterTitle
	};
};
