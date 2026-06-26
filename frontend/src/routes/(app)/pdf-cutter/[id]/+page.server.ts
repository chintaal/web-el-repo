import type { PageServerLoad } from './$types';
import { redirect } from '@sveltejs/kit';

/** Legacy URL — redirect to the current /tb/pdf-cutter route. */
export const load: PageServerLoad = async ({ params, url }) => {
	const suffix = url.search ? url.search : '';
	throw redirect(307, `/tb/pdf-cutter/${params.id}${suffix}`);
};
