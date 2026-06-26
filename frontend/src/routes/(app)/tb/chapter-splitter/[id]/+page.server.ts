import { apiClient, APIClient } from '$lib/api/client';
import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';
import { redirect } from '@sveltejs/kit';

/**
 * Minimal preload for chapter-splitter: only book metadata is needed initially.
 * Chapter data is fetched interactively based on user actions in the workflow.
 */
export const load: PageServerLoad = async ({ params }) => {
	const bookId = parseInt(params.id, 10);
	throw redirect(307, `/tb/books/${bookId}/chapter-splitter`);
};
