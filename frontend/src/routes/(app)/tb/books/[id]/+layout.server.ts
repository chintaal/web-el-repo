import { apiClient, APIClient, type APIClientError } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { LayoutServerLoad } from './$types';
import { error } from '@sveltejs/kit';

export const load: LayoutServerLoad = async ({ params, request }) => {
	const bookId = parseInt(params.id, 10);
	const rid = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

	const authHeader = request.headers.get('authorization');
	console.info(
		`[tb/books/+layout.server] rid=${rid} start bookId=${bookId} privateApi=${Boolean(env.PRIVATE_API_URL)} hasAuthHeader=${Boolean(authHeader)}`
	);

	// Host-run frontend SSR does not have browser localStorage auth, so no bearer header.
	// In that case, skip server fetch and let +layout.svelte hydrate via browser API client.
	if (env.PRIVATE_API_URL && !authHeader) {
		console.info(
			`[tb/books/+layout.server] rid=${rid} no auth header during SSR; deferring workspace load to client`
		);
		return {
			bookId,
			book: null,
			cuts: [],
			tree: [],
			stats: null,
			clientHydrate: true,
		};
	}

	const privateClient = env.PRIVATE_API_URL
		? new APIClient(env.PRIVATE_API_URL, () => {
				const raw = authHeader ?? '';
				return raw.startsWith('Bearer ') ? raw.slice(7) : null;
			})
		: null;
	let client = privateClient ?? apiClient;

	const runStep = async <T>(name: string, fn: () => Promise<T>, fallback?: T): Promise<T> => {
		const started = Date.now();
		try {
			const result = await fn();
			console.info(`[tb/books/+layout.server] rid=${rid} step=${name} ok ms=${Date.now() - started}`);
			return result;
		} catch (err: unknown) {
			const msg = err instanceof Error ? err.message : String(err);
			const status =
				typeof err === 'object' &&
				err !== null &&
				'status' in err &&
				typeof (err as APIClientError).status === 'number'
					? (err as APIClientError).status
					: 'n/a';
			console.error(
				`[tb/books/+layout.server] rid=${rid} step=${name} fail status=${status} ms=${Date.now() - started} msg=${msg}`
			);
			if (fallback !== undefined) return fallback;
			throw err;
		}
	};

	try {
		const [book, cuts, tree, stats] = await Promise.all([
			runStep('getBook', () => client.getBook(bookId)),
			runStep('listCuts', () => client.listCuts(bookId)),
			runStep('getChapterTree', () => client.getChapterTree(bookId), []),
			runStep('getChapterStats', () => client.getChapterStats(bookId), null)
		]);

		console.info(`[tb/books/+layout.server] rid=${rid} success bookId=${bookId}`);
		return { book, cuts, tree, stats, bookId };
	} catch (err: unknown) {
		const isNetworkFetchFailure =
			err instanceof Error &&
			typeof err.message === 'string' &&
			err.message.toLowerCase().includes('fetch failed');
		if (privateClient && client === privateClient && isNetworkFetchFailure) {
			console.warn(
				`[tb/books/+layout.server] rid=${rid} private api unreachable (${env.PRIVATE_API_URL}), retrying with host api client`
			);
			client = apiClient;
			try {
				const [book, cuts, tree, stats] = await Promise.all([
					runStep('retry.getBook', () => client.getBook(bookId)),
					runStep('retry.listCuts', () => client.listCuts(bookId)),
					runStep('retry.getChapterTree', () => client.getChapterTree(bookId), []),
					runStep('retry.getChapterStats', () => client.getChapterStats(bookId), null)
				]);
				console.info(`[tb/books/+layout.server] rid=${rid} retry success bookId=${bookId}`);
				return { book, cuts, tree, stats, bookId };
			} catch (retryErr: unknown) {
				const retryMsg = retryErr instanceof Error ? retryErr.message : 'Failed to load book';
				const retryStatus =
					typeof retryErr === 'object' &&
					retryErr !== null &&
					'status' in retryErr &&
					typeof (retryErr as APIClientError).status === 'number'
						? (retryErr as APIClientError).status!
						: 500;
				console.error(
					`[tb/books/+layout.server] rid=${rid} retry fail bookId=${bookId} status=${retryStatus} msg=${retryMsg}`
				);
				throw error(retryStatus, retryMsg);
			}
		}

		const msg = err instanceof Error ? err.message : 'Failed to load book';
		const status =
			typeof err === 'object' &&
			err !== null &&
			'status' in err &&
			typeof (err as APIClientError).status === 'number'
				? (err as APIClientError).status!
				: 500;
		console.error(`[tb/books/+layout.server] rid=${rid} fail bookId=${bookId} status=${status} msg=${msg}`);
		throw error(status, msg);
	}
};
