import type { PageLoad } from './$types';

/** Data comes from the shared +layout.ts loader. Kept as a legacy route alongside
 *  the Studio editor's Export panel. */
export const load: PageLoad = async ({ parent }) => {
	return await parent();
};
