import type { PageLoad } from './$types';

export const load: PageLoad = async ({ parent }) => {
	const { bookId, book } = await parent();
	return { bookId, book };
};
