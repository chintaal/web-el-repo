/**
 * Books Store
 * ===========
 * Lightweight global state for the books list and the currently selected book.
 *
 * This store is intentionally minimal — it holds only what is needed across
 * multiple routes (e.g. a list view and a detail view). For the full workspace
 * state of an open book (cuts, chapters, pipeline step), see `bookWorkspace.ts`.
 *
 * Stores:
 *   books       — Cached list of all books, used by grid/list views
 *   currentBook — Full BookDetail of the book currently open in the workspace
 *   isLoading   — Shared loading flag for book-related screens
 *   error       — Last recoverable error surfaced in the books UI flow
 *
 * Related files:
 *   - frontend/src/lib/tb/stores/bookWorkspace.ts — deeper per-book workspace state
 *   - frontend/src/lib/api/client.ts              — API calls that populate these stores
 *   - frontend/src/routes/tb/books/               — routes that consume these stores
 */
import { writable } from 'svelte/store';
import type { Book, BookDetail } from '$lib/api/client';

/** Cached list of books shown in list/grid views. */
export const books = writable<Book[]>([]);
/** Current book selected for detail/workspace pages. */
export const currentBook = writable<BookDetail | null>(null);
/** Shared loading flag for book-related screens. */
export const isLoading = writable(false);
/** Last recoverable error surfaced in the books UI flow. */
export const error = writable<string | null>(null);
