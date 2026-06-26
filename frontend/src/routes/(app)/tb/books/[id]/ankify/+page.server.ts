import type { PageServerLoad } from './$types';
import { redirect } from '@sveltejs/kit';

/** Book pipeline step — open the full-screen Ankify cut editor. */
export const load: PageServerLoad = async ({ params, url }) => {
	const bookId = params.id;
	const suffix = url.search ? url.search : '';
	throw redirect(307, `/tb/ankify/${bookId}${suffix}`);
};
