import type { PageLoad } from './$types';

/** Data comes from the shared +layout.ts loader. */
export const load: PageLoad = async ({ parent }) => {
	return await parent();
};
