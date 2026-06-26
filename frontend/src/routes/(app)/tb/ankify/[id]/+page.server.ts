import { apiClient, APIClient } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

/**
 * Preload book and existing cuts for the Ankify workflow.
 *
 * The page expects both datasets immediately to render preview + export controls.
 */
export const load: PageServerLoad = async ({ params, request }) => {
	const bookId = parseInt(params.id, 10);
	const authHeader = request.headers.get('authorization');
	if (env.PRIVATE_API_URL && !authHeader) {
		return {
			book: null,
			cuts: [],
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
	
	const [book, cuts] = await Promise.all([
		client.getBook(bookId),
		client.listCuts(bookId)
	]);

	return {
		book,
		cuts,
		bookId
	};
};
