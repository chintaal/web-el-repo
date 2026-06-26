import type { PageServerLoad } from './$types';
import { redirect } from '@sveltejs/kit';

/** Book pipeline step — open the full-screen PDF cutter workspace. */
export const load: PageServerLoad = async ({ params, url }) => {
	const bookId = params.id;
	const searchParams = new URLSearchParams();
	const page = url.searchParams.get('page');
	const chapter = url.searchParams.get('chapter');
	if (page) searchParams.set('page', page);
	if (chapter) searchParams.set('chapter', chapter);
	const suffix = searchParams.toString() ? `?${searchParams}` : '';
	throw redirect(307, `/tb/pdf-cutter/${bookId}${suffix}`);
};
