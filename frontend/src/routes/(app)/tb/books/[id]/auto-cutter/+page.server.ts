import { apiClient, APIClient } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ parent, request }) => {
	const { bookId, book: parentBook } = await parent();
	const authHeader = request.headers.get('authorization');

	// If SSR has no auth, use parent data and hydrate headings in client later.
	if (env.PRIVATE_API_URL && !authHeader) {
		return {
			book: parentBook ?? null,
			headings: [],
			bookId,
			clientHydrate: true
		};
	}

	const client = env.PRIVATE_API_URL
		? new APIClient(env.PRIVATE_API_URL, () => {
			const raw = authHeader ?? '';
			return raw.startsWith('Bearer ') ? raw.slice(7) : null;
		})
		: apiClient;
	const [book, headingsResponse] = await Promise.all([
		Promise.resolve(parentBook ?? null).then((b) => b ?? client.getBook(bookId)),
		client.suggestHeadings(bookId).catch(() => ({ book_id: bookId, headings: [] }))
	]);

	return {
		book,
		headings: headingsResponse.headings,
		bookId
	};
};
