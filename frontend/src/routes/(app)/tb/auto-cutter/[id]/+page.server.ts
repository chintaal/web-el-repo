import { apiClient, APIClient } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

/**
 * Preload book plus heading suggestions used to seed auto-cut generation.
 *
 * Heading suggestion failures are treated as non-fatal so users can still
 * open the page and add anchors manually.
 */
export const load: PageServerLoad = async ({ params, request }) => {
	const bookId = parseInt(params.id, 10);
	const authHeader = request.headers.get('authorization');

	// SSR on host often has no browser token; avoid hard-failing and let client hydrate.
	if (env.PRIVATE_API_URL && !authHeader) {
		return {
			book: null,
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
		client.getBook(bookId),
		client.suggestHeadings(bookId).catch(() => ({ book_id: bookId, headings: [] })),
	]);

	return {
		book,
		headings: headingsResponse.headings,
		bookId
	};
};
