import type { PageLoad } from './$types';
import { apiClient, type Area, type Book } from '$lib/api/client';

/** Client-only: library API calls require a browser Supabase session. */
export const ssr = false;

export type LibraryPageData = {
	areas: Area[];
	unassignedBooks: Book[];
};

async function fetchLibrary(): Promise<LibraryPageData> {
	try {
		const [areas, allBooks] = await Promise.all([
			apiClient.listAreas(),
			apiClient.listBooks()
		]);
		return {
			areas,
			unassignedBooks: allBooks.filter((book) => !book.topic_id)
		};
	} catch {
		return { areas: [], unassignedBooks: [] };
	}
}

export const load: PageLoad = () => {
	// Return the promise so the page can render skeleton UI while data loads
	// in parallel with the route module download.
	return {
		library: fetchLibrary()
	};
};
