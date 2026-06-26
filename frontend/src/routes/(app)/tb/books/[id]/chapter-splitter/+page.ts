import type { PageLoad } from './$types';

export const load: PageLoad = async ({ parent }) => {
	const { bookId, book: layoutBook } = await parent();
	// Reuse book data from parent layout to avoid a redundant SSR fetch.
	return { book: layoutBook, bookId };
};
