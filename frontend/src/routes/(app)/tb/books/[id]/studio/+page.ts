import type { PageLoad } from './$types';

/** Studio editor reuses the shared book layout data (book/cuts/tree/stats). */
export const load: PageLoad = async ({ parent }) => {
	const { bookId, book } = await parent();
	return { bookId, book };
};
