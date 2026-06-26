/**
 * This module provides a typed client for interacting with the Backend API.
 *
 * Purpose:
 * - To offer a central, typed interface for all Frontend-to-Backend communication.
 * - To encapsulate the logic of making HTTP requests (using `fetch`) and handling responses.
 * - To ensure that all API calls from the Svelte components are consistent and correct.
 *
 * Relationships:
 * - This is the primary bridge between the Frontend and the Backend.
 * - It consumes the REST API exposed by the Backend service.
 * - All data types for requests and responses are imported from `./types.ts`.
 * - The `apiClient` singleton instance is imported and used by Svelte stores and components
 *   throughout the application to fetch or mutate data.
 * - The base URL for the API is configured via the `VITE_API_URL` environment variable.
 */
import { getAccessTokenForBackend, getAuthToken } from '$lib/stores/auth';

import type {
	Area, Topic, Book, BookDetail, Cut, DeckDownload,
	DetectionMode, DetectionStatus, Chapter, ChapterSplitResponse,
	ChapterTreeNode, ChapterStats, VerifyResponse, MergeBackResponse,
	HierarchyExport, OcrStatus, OcrExtractResult, SuggestHeadingsResponse,
	HeadingAnchor, LearnResponse, SeedExample, AutoCutGenerateResponse,
	GenerateAutoCutsOptions,
	AcceptCutItem, AcceptCutsResponse,
	DICompareResponse, DIParseResponse,
	CVExampleRegion, CVDetectResponse, CVGenerateResponse,
	CVUploadExamplesResponse, CVAcceptCutItem, CVAcceptResponse,
	CutBatchUpdateItem, Card,
	KnowledgeTree, DraftCutsResponse, DeckPrefs, DeckPlan,
	HeadingExample, AiFrontsResponse,
	TtTag, TtProject, TtTimeEntry, TtTimeEntryInput,
	TtTimeSummary, TtProjectTimeSummary, TtTagTimeSummary, TtDailyTimeSummary
} from './types';

/** Frontend -> backend base URL. Must be set via VITE_API_URL environment variable. */
const API_BASE_URL = import.meta.env.VITE_API_URL;
if (!API_BASE_URL) {
	throw new Error('VITE_API_URL environment variable is required. Set it in frontend/.env or root .env');
}

export * from './types';

/**
 * A lightweight, typed wrapper over the backend REST API.
 *
 * This class provides methods that correspond to the backend's API endpoints.
 * Methods are designed to be simple and return parsed JSON payloads directly,
 * allowing UI components and stores to remain focused on state management
 * rather than the intricacies of HTTP requests.
 *
 * Auth: every request automatically attaches the current Supabase JWT as
 * `Authorization: Bearer <token>` when a session is active. The token is read
 * lazily on each call so it always reflects the latest (possibly refreshed) value.
 */
/** Callback invoked when the API returns 401 or 403. Typically signs out + redirects to /login. */
export type AuthErrorHandler = (status: 401 | 403) => void;
export type APIClientError = Error & { status?: number };

let _globalAuthErrorHandler: AuthErrorHandler | null = null;

/**
 * Register a global handler for 401/403 responses from the API.
 * Call this once at app startup (e.g. in root +layout.svelte).
 */
export function setAuthErrorHandler(handler: AuthErrorHandler): void {
	_globalAuthErrorHandler = handler;
}

export class APIClient {
	private baseURL: string;
	/**
	 * When set (e.g. SSR with `Authorization` forwarded from the incoming request),
	 * used instead of `getAccessTokenForBackend()`. Browser code leaves this unset.
	 */
	private getTokenOverride?: () => string | null | Promise<string | null>;

	constructor(
		baseURL: string = API_BASE_URL,
		getTokenOverride?: () => string | null | Promise<string | null>
	) {
		this.baseURL = baseURL;
		this.getTokenOverride = getTokenOverride;
	}

	/** Build fetch headers with a fresh Bearer token when the user is signed in. */
	private async authHeadersAsync(extra: Record<string, string> = {}): Promise<Record<string, string>> {
		let token: string | null;
		if (this.getTokenOverride) {
			const t = this.getTokenOverride();
			token = t instanceof Promise ? await t : t;
		} else {
			token = await getAccessTokenForBackend();
		}
		const headers: Record<string, string> = { ...extra };
		if (token) {
			headers['Authorization'] = `Bearer ${token}`;
		}
		return headers;
	}

	/**
	 * Fire the global auth error handler for 401/403 responses.
	 * Returns true if the response is an auth error so callers can bail early.
	 */
	private handleAuthError(response: Response): boolean {
		if (response.status === 401 || response.status === 403) {
			_globalAuthErrorHandler?.(response.status as 401 | 403);
			return true;
		}
		return false;
	}

	/**
	 * Thin wrapper over `fetch` that automatically triggers the auth error
	 * handler on 401/403 and throws an `Error` with a user-friendly message.
	 */
	private async apiFetch(input: RequestInfo, init?: RequestInit): Promise<Response> {
		const url =
			typeof input === 'string'
				? input
				: input instanceof Request
					? input.url
					: String(input);
		const method = init?.method ?? (input instanceof Request ? input.method : 'GET');
		const response = await fetch(input, init);
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail =
				body?.detail ||
				(response.status === 401
					? 'Authentication required'
					: response.status === 403
						? 'Access denied'
						: `HTTP ${response.status}`);
			if (response.status === 401 || response.status === 403) {
				this.handleAuthError(response);
			}
			console.error(
				`[APIClient] ${method} ${url} -> ${response.status}`,
				typeof detail === 'string' ? detail : body
			);
			const err = new Error(
				typeof detail === 'string' ? detail : JSON.stringify(detail)
			) as APIClientError;
			err.status = response.status;
			throw err;
		}
		return response;
	}


	/** Attach the current access token as a query param for browser URL consumers like <img> and direct downloads. */
	private withAccessToken(rawUrl: string): string {
		const token = getAuthToken();
		if (!token) return rawUrl;
		const url = new URL(rawUrl);
		url.searchParams.set('access_token', token);
		return url.toString();
	}

	// ---------------------------------------------------------------------------
	// Areas API
	// Endpoints for managing knowledge areas (the top-level organizational unit).
	// ---------------------------------------------------------------------------

	async createArea(data: { name: string; description?: string; icon?: string; color?: string }): Promise<Area> {
		const response = await this.apiFetch(`${this.baseURL}/areas/`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(data)
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to create area');
		}
		return response.json();
	}

	async listAreas(): Promise<Area[]> {
		const response = await this.apiFetch(`${this.baseURL}/areas/`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch areas');
		return response.json();
	}

	async getArea(areaId: number): Promise<Area> {
		const response = await this.apiFetch(`${this.baseURL}/areas/${areaId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch area');
		return response.json();
	}

	async updateArea(areaId: number, updates: { name?: string; description?: string; icon?: string; color?: string; sort_order?: number }): Promise<Area> {
		const response = await this.apiFetch(`${this.baseURL}/areas/${areaId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to update area');
		}
		return response.json();
	}

	async deleteArea(areaId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/areas/${areaId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete area');
	}

	async reorderAreas(orderedIds: number[]): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/areas/reorder`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ ordered_ids: orderedIds })
		});
		if (!response.ok) throw new Error('Failed to reorder areas');
	}

	async searchAreas(query: string): Promise<Area[]> {
		const response = await this.apiFetch(`${this.baseURL}/areas/search/${encodeURIComponent(query)}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to search areas');
		return response.json();
	}

	// ---------------------------------------------------------------------------
	// Topics API
	// Endpoints for managing topics, which belong to areas.
	// ---------------------------------------------------------------------------

	async createTopic(data: { area_id: number; name: string; description?: string; icon?: string; color?: string }): Promise<Topic> {
		const response = await this.apiFetch(`${this.baseURL}/topics/`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(data)
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to create topic');
		}
		return response.json();
	}

	async listTopics(areaId?: number): Promise<Topic[]> {
		const params = new URLSearchParams();
		if (areaId !== undefined) params.append('area_id', areaId.toString());
		const response = await this.apiFetch(`${this.baseURL}/topics/?${params}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch topics');
		return response.json();
	}

	async getTopic(topicId: number): Promise<Topic> {
		const response = await this.apiFetch(`${this.baseURL}/topics/${topicId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch topic');
		return response.json();
	}

	async updateTopic(topicId: number, updates: { name?: string; description?: string; icon?: string; color?: string; sort_order?: number }): Promise<Topic> {
		const response = await this.apiFetch(`${this.baseURL}/topics/${topicId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to update topic');
		}
		return response.json();
	}

	async deleteTopic(topicId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/topics/${topicId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete topic');
	}

	async moveTopic(topicId: number, areaId: number): Promise<Topic> {
		const response = await this.apiFetch(`${this.baseURL}/topics/${topicId}/move`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ area_id: areaId })
		});
		if (!response.ok) throw new Error('Failed to move topic');
		return response.json();
	}

	async reorderTopics(areaId: number, orderedIds: number[]): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/topics/reorder`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ area_id: areaId, ordered_ids: orderedIds })
		});
		if (!response.ok) throw new Error('Failed to reorder topics');
	}

	async moveBookToTopic(bookId: number, topicId: number | null): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/topics/books/${bookId}/move`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ topic_id: topicId })
		});
		if (!response.ok) throw new Error('Failed to move book');
	}

	async searchTopics(query: string): Promise<Topic[]> {
		const response = await this.apiFetch(`${this.baseURL}/topics/search/${encodeURIComponent(query)}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to search topics');
		return response.json();
	}

	// ---------------------------------------------------------------------------
	// Books API
	// Endpoints for managing PDF books. All these routes are prefixed with `/tb`.
	// ---------------------------------------------------------------------------

	/**
	 * Uploads a PDF file and its associated metadata.
	 * This method uses multipart/form-data to send the file and structured fields
	 * in a single request, which is how the backend expects file uploads.
	 */
	async uploadBook(file: File, title?: string, type?: string, notes?: string, topicId?: number, author?: string, description?: string): Promise<Book> {
		const formData = new FormData();
		formData.append('file', file);
		if (title) formData.append('title', title);
		if (type) formData.append('book_type', type);
		if (notes) formData.append('notes', notes);
		if (topicId) formData.append('topic_id', topicId.toString());
		if (author) formData.append('author', author);
		if (description) formData.append('description', description);

		const response = await this.apiFetch(`${this.baseURL}/tb/books/`, {
			method: 'POST',
			headers: await this.authHeadersAsync(),
			body: formData
		});

		if (!response.ok) throw new Error('Upload failed');
		return response.json();
	}

	async listBooks(skip = 0, limit = 100, type?: string): Promise<Book[]> {
		const params = new URLSearchParams({
			skip: skip.toString(),
			limit: limit.toString()
		});
		if (type) params.append('book_type', type);

		const response = await this.apiFetch(`${this.baseURL}/tb/books/?${params}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch books');
		return response.json();
	}

	async getBook(bookId: number): Promise<BookDetail> {
		const response = await this.apiFetch(`${this.baseURL}/tb/books/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch book');
		return response.json();
	}

	async updateBook(
		bookId: number,
		updates: { title?: string; type?: string; notes?: string }
	): Promise<Book> {
		const response = await this.apiFetch(`${this.baseURL}/tb/books/${bookId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});

		if (!response.ok) throw new Error('Failed to update book');
		return response.json();
	}

	async deleteBook(bookId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/books/${bookId}`, {
			method: 'DELETE',
			headers: await this.authHeadersAsync()
		});

		if (!response.ok) throw new Error('Failed to delete book');
	}

	// ---------------------------------------------------------------------------
	// Cuts API
	// Endpoints for managing "cuts," which are rectangular regions selected
	// by the user on a PDF page.
	// ---------------------------------------------------------------------------

	async createCut(cut: Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'>): Promise<Cut> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cuts/`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(cut)
		});

		if (!response.ok) throw new Error('Failed to create cut');
		return response.json();
	}

	async createCutsBatch(cuts: Omit<Cut, 'id' | 'created_at' | 'updated_at' | 'version'>[]): Promise<Cut[]> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cuts/batch`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(cuts)
		});

		if (!response.ok) throw new Error('Failed to create cuts');
		return response.json();
	}

	async listCuts(bookId?: number, pageNumber?: number): Promise<Cut[]> {
		const params = new URLSearchParams();
		if (bookId) params.append('book_id', bookId.toString());
		if (pageNumber) params.append('page_number', pageNumber.toString());

		const response = await this.apiFetch(`${this.baseURL}/tb/cuts/?${params}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch cuts');
		return response.json();
	}

	async updateCut(cutId: number, updates: Partial<Cut>): Promise<Cut> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cuts/${cutId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});

		if (!response.ok) throw new Error('Failed to update cut');
		return response.json();
	}

	async deleteCut(cutId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cuts/${cutId}`, {
			method: 'DELETE',
			headers: await this.authHeadersAsync()
		});

		if (!response.ok) throw new Error('Failed to delete cut');
	}

	async deleteAllCuts(bookId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cuts/book/${bookId}`, {
			method: 'DELETE',
			headers: await this.authHeadersAsync()
		});

		if (!response.ok) throw new Error('Failed to delete all cuts');
	}

	async updateCutsBatch(items: CutBatchUpdateItem[]): Promise<Cut[]> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cuts/batch`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ items })
		});

		if (response.status === 409) {
			const detail = await response.json();
			throw new Error(detail.detail || 'Version conflict');
		}
		if (!response.ok) throw new Error('Failed to batch update cuts');
		return response.json();
	}

	// ---------------------------------------------------------------------------
	// PDF Rendering API
	// ---------------------------------------------------------------------------

	/**
	 * Constructs a stable URL for rendering a PDF page as an image.
	 * This is used directly in `<img>` tags for lazy loading page previews.
	 */
	getPageImageURL(bookId: number, pageNumber: number, dpi?: number): string {
		const params = new URLSearchParams();
		if (dpi) params.append('dpi', dpi.toString());
		return this.withAccessToken(`${this.baseURL}/tb/pdf/books/${bookId}/pages/${pageNumber}?${params}`);
	}

	async getPageDimensions(
		bookId: number,
		pageNumber: number
	): Promise<{ page_number: number; width: number; height: number }> {
		const response = await this.apiFetch(
			`${this.baseURL}/tb/pdf/books/${bookId}/pages/${pageNumber}/dimensions`,
			{ headers: await this.authHeadersAsync() }
		);
		if (!response.ok) throw new Error('Failed to fetch dimensions');
		return response.json();
	}

	getCutImageURL(bookId: number, cutId: number): string {
		return this.withAccessToken(`${this.baseURL}/tb/pdf/books/${bookId}/cuts/${cutId}/extract`);
	}

	// ---------------------------------------------------------------------------
	// Knowledge Tree API (new PDF tree-cutter)
	// ---------------------------------------------------------------------------

	/** Parse the book into a knowledge tree (or return the cached one). */
	async parseTree(bookId: number, force = false): Promise<KnowledgeTree> {
		const params = new URLSearchParams();
		if (force) params.append('force', 'true');
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/parse/${bookId}?${params}`, {
			method: 'POST',
			headers: await this.authHeadersAsync()
		});
		return response.json();
	}

	/** Fetch the persisted tree. Returns null when no tree exists yet (404). */
	async getTree(bookId: number): Promise<KnowledgeTree | null> {
		try {
			const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}`, {
				headers: await this.authHeadersAsync()
			});
			return response.json();
		} catch (err) {
			if ((err as APIClientError).status === 404) return null;
			throw err;
		}
	}

	/** Save an edited tree (optimistic-locked on version). */
	async saveTree(
		bookId: number,
		tree: KnowledgeTree,
		expectedVersion?: number | null
	): Promise<KnowledgeTree> {
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ tree, expected_version: expectedVersion ?? null })
		});
		return response.json();
	}

	/** Generate draft Anki Cut rows from the saved tree, applying deck-builder prefs. */
	async draftCutsFromTree(bookId: number, prefs?: DeckPrefs | null, replace = true): Promise<DraftCutsResponse> {
		const params = new URLSearchParams();
		params.append('replace', replace ? 'true' : 'false');
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}/draft-cuts?${params}`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(prefs ?? {})
		});
		return response.json();
	}

	/** Dry-run projection of the cards/subdecks the given prefs would produce. */
	async treeDeckPlan(bookId: number, prefs?: DeckPrefs | null): Promise<DeckPlan> {
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}/deck-plan`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(prefs ?? {})
		});
		return response.json();
	}

	/** Build a hierarchical Anki deck (subdecks from the tree path) and return the .apkg blob. */
	async generateTreeDeck(bookId: number, prefs?: DeckPrefs | null): Promise<DeckDownload> {
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}/generate-deck`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(prefs ?? {})
		});
		if (!response.ok) {
			let detail = 'Failed to generate deck';
			try { detail = (await response.json())?.detail ?? detail; } catch { /* non-JSON */ }
			throw new Error(detail);
		}
		const blob = await response.blob();
		const disposition = response.headers.get('content-disposition') || '';
		const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
		const plainMatch = disposition.match(/filename="?([^";]+)"?/i);
		const rawName = utf8Match?.[1] || plainMatch?.[1] || `book_${bookId}.apkg`;
		return { blob, filename: decodeURIComponent(rawName) };
	}

	/** Teach-by-example detection: re-parse the book guided by marked headings. */
	async assistDetectTree(bookId: number, examples: HeadingExample[]): Promise<KnowledgeTree> {
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}/assist-detect`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ examples })
		});
		return response.json();
	}

	/** Opt-in: generate AI pretesting front cues for testable blocks (via core AI router). */
	async aiFronts(bookId: number, blockIds?: string[] | null): Promise<AiFrontsResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}/ai-fronts`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ block_ids: blockIds ?? null })
		});
		if (!response.ok) {
			let detail = 'AI fronts unavailable';
			try { detail = (await response.json())?.detail ?? detail; } catch { /* non-JSON */ }
			throw new Error(detail);
		}
		return response.json();
	}

	/** Normalized text-line bboxes for one page — used by the editor for snap-to-text. */
	async getTreePageLines(bookId: number, page: number): Promise<{ page: number; lines: [number, number, number, number][] }> {
		const response = await this.apiFetch(`${this.baseURL}/tb/tree/${bookId}/page-lines/${page}`, {
			headers: await this.authHeadersAsync()
		});
		return response.json();
	}

	// ---------------------------------------------------------------------------
	// Anki Deck Generation API
	// ---------------------------------------------------------------------------

	async generateDeck(
		bookId: number,
		deckName?: string,
		cutIds?: number[]
	): Promise<DeckDownload> {
		const response = await this.apiFetch(`${this.baseURL}/tb/anki/generate`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				deck_name: deckName,
				cut_ids: cutIds
			})
		});

		if (!response.ok) throw new Error('Failed to generate deck');

		const blob = await response.blob();
		// Parse the filename from the Content-Disposition header.
		const disposition = response.headers.get('content-disposition') || '';
		const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
		const plainMatch = disposition.match(/filename="?([^";]+)"?/i);
		const rawName = utf8Match?.[1] || plainMatch?.[1] || `book_${bookId}.apkg`;
		const filename = decodeURIComponent(rawName);

		return { blob, filename };
	}

	async previewDeck(bookId: number): Promise<{
		book_id: number;
		book_title: string;
		total_cuts: number;
		total_pages: number;
		estimated_deck_name: string;
	}> {
		const response = await this.apiFetch(`${this.baseURL}/tb/anki/preview/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch preview');
		return response.json();
	}

	getDeckDownloadURL(bookId: number, deckName?: string): string {
		const url = new URL(`${this.baseURL}/tb/anki/download/${bookId}`);
		if (deckName) {
			url.searchParams.set('deck_name', deckName);
		}
		return this.withAccessToken(url.toString());
	}

	// PDF Cutter API
	async exportCutsAsZip(bookId: number, cutIds?: number[]): Promise<Blob> {
		const response = await this.apiFetch(`${this.baseURL}/tb/pdf-cutter/export-zip`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				cut_ids: cutIds
			})
		});

		if (!response.ok) throw new Error('Failed to export cuts as ZIP');
		return response.blob();
	}

	async previewCutterExport(bookId: number): Promise<{
		book_id: number;
		book_title: string;
		total_cuts: number;
		included_cuts: number;
		excluded_cuts: number;
		total_pages: number;
	}> {
		const response = await this.apiFetch(`${this.baseURL}/tb/pdf-cutter/preview/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch export preview');
		return response.json();
	}

	// Chapters API
	/**
	 * Detect chapter boundaries using the selected backend mode.
	 *
	 * `markdownText` is only sent for markdown-based detection so this method can
	 * stay as a single entry point for most UI flows.
	 */
	async detectChapters(
		bookId: number,
		forceRedetect = false,
		mode: DetectionMode = 'legacy',
		markdownText?: string
	): Promise<DetectionStatus> {
		const body: Record<string, unknown> = {
			book_id: bookId,
			force_redetect: forceRedetect,
			mode
		};
		if (markdownText) body.markdown_text = markdownText;

		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/detect`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(body)
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async detectLegacyIndex(
		bookId: number,
		indexFile: File,
		forceRedetect = false
	): Promise<DetectionStatus> {
		const formData = new FormData();
		formData.append('book_id', bookId.toString());
		formData.append('force_redetect', forceRedetect.toString());
		formData.append('index_file', indexFile);

		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/detect-legacy-index`, {
			method: 'POST',
			headers: await this.authHeadersAsync(),
			body: formData
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async detectFromMarkdown(
		bookId: number,
		markdownText: string,
		forceRedetect = false
	): Promise<DetectionStatus> {
		const formData = new FormData();
		formData.append('book_id', bookId.toString());
		formData.append('force_redetect', forceRedetect.toString());
		formData.append('markdown_text', markdownText);

		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/detect-from-markdown`, {
			method: 'POST',
			headers: await this.authHeadersAsync(),
			body: formData
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async detectFromMarkdownFile(
		bookId: number,
		mdFile: File,
		forceRedetect = false
	): Promise<DetectionStatus> {
		// File upload endpoints use multipart data instead of JSON.
		const formData = new FormData();
		formData.append('book_id', bookId.toString());
		formData.append('force_redetect', forceRedetect.toString());
		formData.append('markdown_file', mdFile);

		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/detect-from-markdown-file`, {
			method: 'POST',
			headers: await this.authHeadersAsync(),
			body: formData
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async compareDocumentIntelligenceEngines(bookId: number): Promise<DICompareResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/compare-engines`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId })
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async parsePdf(file: File): Promise<DIParseResponse> {
		const form = new FormData();
		form.append('file', file, file.name);
		const response = await this.apiFetch(`${this.baseURL}/tb/di/parse`, {
			method: 'POST',
			headers: await this.authHeadersAsync(),
			body: form,
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async listChapters(bookId: number, level?: number): Promise<Chapter[]> {
		const params = new URLSearchParams({ book_id: bookId.toString() });
		if (level !== undefined) params.append('level', level.toString());
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/?${params}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch chapters');
		return response.json();
	}

	async getChapter(chapterId: number): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/${chapterId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch chapter');
		return response.json();
	}

	async updateChapter(
		chapterId: number,
		updates: {
			title?: string;
			start_page?: number;
			end_page?: number;
			level?: number;
			status?: string;
			slug?: string;
			markdown_path?: string;
			topic_tree_json?: Record<string, unknown>;
			notes?: string;
			processing_status?: string;
			processing_error?: string | null;
		}
	): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/${chapterId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});
		if (!response.ok) throw new Error('Failed to update chapter');
		return response.json();
	}

	async deleteChapter(chapterId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/${chapterId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete chapter');
	}

	async deleteAllChapters(bookId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/book/${bookId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete chapters');
	}

	async splitChapters(bookId: number, chapterIds?: number[], splitLevel = 0): Promise<ChapterSplitResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/split`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, chapter_ids: chapterIds, split_level: splitLevel })
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async splitSubchapters(parentChapterId: number): Promise<ChapterSplitResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/split-sub`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ parent_chapter_id: parentChapterId })
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			const detail = body?.detail ?? `HTTP ${response.status}`;
			throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
		}
		return response.json();
	}

	async getChapterTree(bookId: number): Promise<ChapterTreeNode[]> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/tree/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch chapter tree');
		return response.json();
	}

	async getChapterStats(bookId: number): Promise<ChapterStats> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/stats/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch stats');
		return response.json();
	}

	async toggleChapterExclude(chapterId: number): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/${chapterId}/toggle-exclude`, {
			method: 'PATCH',
			headers: await this.authHeadersAsync()
		});
		if (!response.ok) throw new Error('Failed to toggle chapter exclusion');
		return response.json();
	}

	async batchExcludeChapters(chapterIds: number[], excluded: boolean, exclusionReason?: string): Promise<{ updated: number; excluded: boolean }> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/batch-exclude`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ chapter_ids: chapterIds, excluded, exclusion_reason: exclusionReason })
		});
		if (!response.ok) throw new Error('Failed to batch exclude chapters');
		return response.json();
	}

	async includeOnlyChapters(bookId: number, chapterIds: number[]): Promise<{ included: number; excluded: number }> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/include-only`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, chapter_ids: chapterIds })
		});
		if (!response.ok) throw new Error('Failed to replace chapter inclusion');
		return response.json();
	}

	async promoteChapter(chapterId: number): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/promote`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ chapter_id: chapterId })
		});
		if (!response.ok) throw new Error('Failed to promote chapter');
		return response.json();
	}

	async demoteChapter(chapterId: number): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/demote`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ chapter_id: chapterId })
		});
		if (!response.ok) throw new Error('Failed to demote chapter');
		return response.json();
	}

	async mergeChapters(chapterIds: number[]): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/merge`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ chapter_ids: chapterIds })
		});
		if (!response.ok) throw new Error('Failed to merge chapters');
		return response.json();
	}

	async reorderChapters(bookId: number, orderedIds: number[]): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/reorder`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, ordered_ids: orderedIds })
		});
		if (!response.ok) throw new Error('Failed to reorder chapters');
	}

	async downloadChapterPdf(chapterId: number): Promise<Blob> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/download/${chapterId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to download chapter');
		return response.blob();
	}

	async downloadAllChaptersZip(bookId: number): Promise<Blob> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/download-all/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to download chapters zip');
		return response.blob();
	}

	getChapterPreviewUrl(chapterId: number, dpi = 100): string {
		return this.withAccessToken(`${this.baseURL}/tb/chapters/preview/${chapterId}/page?dpi=${dpi}`);
	}

	// Verify splits
	async verifySplits(bookId: number, chapterIds?: number[]): Promise<VerifyResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/verify`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, chapter_ids: chapterIds })
		});
		if (!response.ok) throw new Error('Failed to verify splits');
		return response.json();
	}

	// Re-merge split PDFs
	async mergeSplitPdfs(chapterIds: number[], outputName?: string): Promise<MergeBackResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/merge-pdfs`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ chapter_ids: chapterIds, output_name: outputName })
		});
		if (!response.ok) throw new Error('Failed to merge PDFs');
		return response.json();
	}

	async downloadMergedPdf(chapterIds: number[]): Promise<Blob> {
		const response = await this.apiFetch(
			`${this.baseURL}/tb/chapters/merge-pdfs/download?chapter_ids=${chapterIds.join(',')}`,
			{ headers: await this.authHeadersAsync() }
		);
		if (!response.ok) throw new Error('Failed to download merged PDF');
		return response.blob();
	}

	// Export hierarchy
	async exportHierarchy(bookId: number): Promise<HierarchyExport> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/export/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to export hierarchy');
		return response.json();
	}

	getExportHierarchyUrl(bookId: number): string {
		return this.withAccessToken(`${this.baseURL}/tb/chapters/export/${bookId}`);
	}

	// ── OCR ──────────────────────────────────────

	async getOcrStatus(bookId: number): Promise<OcrStatus> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/ocr/status/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to get OCR status');
		return response.json();
	}

	async ocrExtractText(bookId: number, pages?: number[], backend: string = 'auto'): Promise<OcrExtractResult> {
		const params = new URLSearchParams();
		// Backend accepts repeated `pages` query keys: ?pages=1&pages=2...
		if (pages?.length) pages.forEach(p => params.append('pages', p.toString()));
		if (backend !== 'auto') params.set('backend', backend);
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/ocr/extract/${bookId}?${params}`, {
			method: 'POST',
			headers: await this.authHeadersAsync()
		});
		if (!response.ok) throw new Error('OCR extraction failed');
		return response.json();
	}

	// ── Auto Cutter API ──────────────────────────────

	async suggestHeadings(bookId: number): Promise<SuggestHeadingsResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/auto-cutter/suggest-headings/${bookId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch heading suggestions');
		return response.json();
	}

	async learnFromAnchors(bookId: number, anchors: HeadingAnchor[]): Promise<LearnResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/auto-cutter/learn-from-anchors`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, anchors })
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to learn from anchors');
		}
		return response.json();
}

	/** Train from user-drawn regions on the PDF (Ankify-style selection). */
	async learnFromExamples(bookId: number, examples: SeedExample[]): Promise<LearnResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/auto-cutter/learn`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, examples })
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to learn from examples');
		}
		return response.json();
	}

	async generateAutoCuts(
		bookId: number,
		anchors: HeadingAnchor[],
		options: GenerateAutoCutsOptions = {}
	): Promise<AutoCutGenerateResponse> {
		const {
			protectFigures = true,
			protectTables = true,
			useLearnedModel = false,
			useQuestionDetection = false,
			useAutoSegment = false,
			useHybridExtraction = false,
			useTwoStageCuts = true,
			useReliablePipeline = true,
		} = options;

		const reliable =
			useReliablePipeline && !useQuestionDetection;

		const response = await this.apiFetch(`${this.baseURL}/tb/auto-cutter/generate`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				anchors,
				protect_figures: protectFigures,
				protect_tables: protectTables,
				use_learned_model: useLearnedModel,
				use_question_detection: useQuestionDetection,
				use_auto_segment: useAutoSegment,
				use_hybrid_extraction: useHybridExtraction,
				use_two_stage_cuts: useTwoStageCuts,
				use_reliable_pipeline: reliable,
			})
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to generate auto cuts');
		}
		return response.json();
	}

	async acceptAutoCuts(bookId: number, cuts: AcceptCutItem[]): Promise<AcceptCutsResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/auto-cutter/accept`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, cuts })
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to accept cuts');
		}
		return response.json();
	}

	/** Generate a mega Anki deck with per-chapter subdecks. */
	async generateMegaDeck(
		bookId: number,
		hierarchyMode: 'flat' | 'by_chapter' | 'by_section' = 'by_chapter',
		chapterIds?: number[],
		deckName?: string
	): Promise<DeckDownload> {
		const response = await this.apiFetch(`${this.baseURL}/tb/anki/generate-mega`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				hierarchy_mode: hierarchyMode,
				chapter_ids: chapterIds ?? null,
				deck_name: deckName ?? null
			})
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to generate mega deck');
		}
		const blob = await response.blob();
		// Parse RFC 5987 and legacy filename formats from Content-Disposition.
		const disposition = response.headers.get('content-disposition') || '';
		const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
		const plainMatch = disposition.match(/filename="?([^";]+)"?/i);
		const rawName = utf8Match?.[1] || plainMatch?.[1] || `book_${bookId}_mega.apkg`;
		return { blob, filename: decodeURIComponent(rawName) };
	}

	/** Push mega deck to Anki via AnkiConnect. */
	async pushMegaDeck(
		bookId: number,
		hierarchyMode: 'flat' | 'by_chapter' | 'by_section' = 'by_chapter',
		chapterIds?: number[],
		deckName?: string
	): Promise<{ decks: number; notes: number }> {
		const response = await this.apiFetch(`${this.baseURL}/tb/anki/push-mega`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				hierarchy_mode: hierarchyMode,
				chapter_ids: chapterIds ?? null,
				deck_name: deckName ?? null
			})
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to push to Anki. Is AnkiConnect running?');
		}
		return response.json();
	}

	// ── CV Auto Cards Maker API ──────────────────────

	/** Upload positive/negative example regions for CV heading guidance. */
	async cvUploadExamples(
		bookId: number,
		positiveRegions: CVExampleRegion[] = [],
		negativeRegions: CVExampleRegion[] = [],
	): Promise<CVUploadExamplesResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cv-cards/upload-examples`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				positive_regions: positiveRegions,
				negative_regions: negativeRegions,
			})
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to upload CV examples');
		}
		return response.json();
	}

	/** Detect headings using the CV engine. */
	async cvDetectHeadings(
		bookId: number,
		startPage = 1,
		endPage?: number,
		useExamples = false,
	): Promise<CVDetectResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cv-cards/detect`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				start_page: startPage,
				end_page: endPage ?? null,
				use_examples: useExamples,
			})
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to detect headings');
		}
		return response.json();
	}

	/** Generate cards using the CV engine (detect + pair with content). */
	async cvGenerateCards(
		bookId: number,
		startPage = 1,
		endPage?: number,
		useExamples = false,
		protectFigures = true,
		protectTables = true,
		minConfidence?: number,
	): Promise<CVGenerateResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cv-cards/generate`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({
				book_id: bookId,
				start_page: startPage,
				end_page: endPage ?? null,
				use_examples: useExamples,
				protect_figures: protectFigures,
				protect_tables: protectTables,
				min_confidence: minConfidence ?? null,
			})
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to generate CV cards');
		}
		return response.json();
	}

	/** Accept CV-generated cards and persist to database. */
	async cvAcceptCards(bookId: number, cuts: CVAcceptCutItem[]): Promise<CVAcceptResponse> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cv-cards/accept`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ book_id: bookId, cuts })
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to accept CV cards');
		}
		return response.json();
	}

	// ── Cards API ──────────────────────────────

	async createCard(data: {
		book_id: number;
		chapter_id: number;
		card_name: string;
		front?: string;
		back?: string;
		image_path?: string;
		card_type?: string;
		source_reference?: string;
		topic_key?: string;
		difficulty?: number;
		order?: number;
	}): Promise<Card> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cards/`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(data)
		});
		if (!response.ok) {
			const body = await response.json().catch(() => null);
			throw new Error(body?.detail || 'Failed to create card');
		}
		return response.json();
	}

	async listCards(bookId?: number, chapterId?: number, cardType?: string): Promise<Card[]> {
		const params = new URLSearchParams();
		if (bookId !== undefined) params.append('book_id', bookId.toString());
		if (chapterId !== undefined) params.append('chapter_id', chapterId.toString());
		if (cardType) params.append('card_type', cardType);
		const response = await this.apiFetch(`${this.baseURL}/tb/cards/?${params}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch cards');
		return response.json();
	}

	async listChapterCards(chapterId: number): Promise<Card[]> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cards/chapter/${chapterId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch chapter cards');
		return response.json();
	}

	async getCard(cardId: number): Promise<Card> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cards/${cardId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch card');
		return response.json();
	}

	async updateCard(cardId: number, updates: {
		card_name?: string;
		front?: string;
		back?: string;
		image_path?: string;
		card_type?: string;
		source_reference?: string;
		topic_key?: string;
		difficulty?: number;
		order?: number;
	}): Promise<Card> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cards/${cardId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});
		if (!response.ok) throw new Error('Failed to update card');
		return response.json();
	}

	async deleteCard(cardId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cards/${cardId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete card');
	}

	async deleteChapterCards(chapterId: number): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/tb/cards/chapter/${chapterId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete chapter cards');
	}

	// ── Chapter Workspace API ──────────────────

	async updateTopicTree(chapterId: number, topicTree: Record<string, unknown>): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/${chapterId}/topic-tree`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(topicTree)
		});
		if (!response.ok) throw new Error('Failed to update topic tree');
		return response.json();
	}

	async updateProcessingStatus(chapterId: number, status: string, error?: string | null): Promise<Chapter> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/${chapterId}/processing-status`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify({ processing_status: status, processing_error: error ?? null })
		});
		if (!response.ok) throw new Error('Failed to update processing status');
		return response.json();
	}

	async getChapterWorkspaceSummary(chapterId: number): Promise<{
		chapter_id: number;
		title: string;
		slug?: string;
		page_range: string;
		page_count: number;
		level: number;
		processing_status: string;
		processing_error?: string;
		card_count: number;
		topic_node_count: number;
		has_notes: boolean;
		has_split_file: boolean;
		has_markdown: boolean;
	}> {
		const response = await this.apiFetch(`${this.baseURL}/tb/chapters/${chapterId}/workspace-summary`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch workspace summary');
		return response.json();
	}

	// ---------------------------------------------------------------------------
	// TimeTunes API
	// Time tracking: entries, projects, tags, and analytics.
	// ---------------------------------------------------------------------------

	async createTimeEntry(data: TtTimeEntryInput): Promise<TtTimeEntry> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/time-entries/`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(data)
		});
		if (!response.ok) throw new Error('Failed to create time entry');
		return response.json();
	}

	async listTimeEntries(params?: {
		startDate?: string;
		endDate?: string;
		projectId?: string;
		tagId?: string;
		skip?: number;
		limit?: number;
	}): Promise<TtTimeEntry[]> {
		const qs = new URLSearchParams();
		if (params?.startDate) qs.set('start_date', params.startDate);
		if (params?.endDate) qs.set('end_date', params.endDate);
		if (params?.projectId) qs.set('project_id', params.projectId);
		if (params?.tagId) qs.set('tag_id', params.tagId);
		if (params?.skip != null) qs.set('skip', String(params.skip));
		if (params?.limit != null) qs.set('limit', String(params.limit));
		const query = qs.toString() ? `?${qs.toString()}` : '';
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/time-entries/${query}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch time entries');
		return response.json();
	}

	async getTimeEntry(timeEntryId: string): Promise<TtTimeEntry> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/time-entries/${timeEntryId}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch time entry');
		return response.json();
	}

	async updateTimeEntry(timeEntryId: string, updates: Partial<TtTimeEntryInput>): Promise<TtTimeEntry> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/time-entries/${timeEntryId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});
		if (!response.ok) throw new Error('Failed to update time entry');
		return response.json();
	}

	async deleteTimeEntry(timeEntryId: string): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/time-entries/${timeEntryId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete time entry');
	}

	async createTtProject(data: { name: string; description?: string; color?: string; is_archived?: boolean }): Promise<TtProject> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/projects/`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(data)
		});
		if (!response.ok) throw new Error('Failed to create project');
		return response.json();
	}

	async listTtProjects(): Promise<TtProject[]> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/projects/`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch projects');
		return response.json();
	}

	async updateTtProject(projectId: string, updates: { name?: string; description?: string; color?: string; is_archived?: boolean }): Promise<TtProject> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/projects/${projectId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});
		if (!response.ok) throw new Error('Failed to update project');
		return response.json();
	}

	async deleteTtProject(projectId: string): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/projects/${projectId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete project');
	}

	async createTtTag(data: { name: string; color?: string }): Promise<TtTag> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/tags/`, {
			method: 'POST',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(data)
		});
		if (!response.ok) throw new Error('Failed to create tag');
		return response.json();
	}

	async listTtTags(): Promise<TtTag[]> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/tags/`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch tags');
		return response.json();
	}

	async updateTtTag(tagId: string, updates: { name?: string; color?: string }): Promise<TtTag> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/tags/${tagId}`, {
			method: 'PUT',
			headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
			body: JSON.stringify(updates)
		});
		if (!response.ok) throw new Error('Failed to update tag');
		return response.json();
	}

	async deleteTtTag(tagId: string): Promise<void> {
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/tags/${tagId}`, { method: 'DELETE', headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to delete tag');
	}

	async getTtTimeSummary(params?: { startDate?: string; endDate?: string; projectId?: string }): Promise<TtTimeSummary> {
		const qs = new URLSearchParams();
		if (params?.startDate) qs.set('start_date', params.startDate);
		if (params?.endDate) qs.set('end_date', params.endDate);
		if (params?.projectId) qs.set('project_id', params.projectId);
		const query = qs.toString() ? `?${qs.toString()}` : '';
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/analytics/summary${query}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch time summary');
		return response.json();
	}

	async getTtTimeByProject(params?: { startDate?: string; endDate?: string }): Promise<TtProjectTimeSummary[]> {
		const qs = new URLSearchParams();
		if (params?.startDate) qs.set('start_date', params.startDate);
		if (params?.endDate) qs.set('end_date', params.endDate);
		const query = qs.toString() ? `?${qs.toString()}` : '';
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/analytics/by-project${query}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch time-by-project summary');
		return response.json();
	}

	async getTtTimeByTag(params?: { startDate?: string; endDate?: string }): Promise<TtTagTimeSummary[]> {
		const qs = new URLSearchParams();
		if (params?.startDate) qs.set('start_date', params.startDate);
		if (params?.endDate) qs.set('end_date', params.endDate);
		const query = qs.toString() ? `?${qs.toString()}` : '';
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/analytics/by-tag${query}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch time-by-tag summary');
		return response.json();
	}

	async getTtTimeByDay(params?: { startDate?: string; endDate?: string; projectId?: string }): Promise<TtDailyTimeSummary[]> {
		const qs = new URLSearchParams();
		if (params?.startDate) qs.set('start_date', params.startDate);
		if (params?.endDate) qs.set('end_date', params.endDate);
		if (params?.projectId) qs.set('project_id', params.projectId);
		const query = qs.toString() ? `?${qs.toString()}` : '';
		const response = await this.apiFetch(`${this.baseURL}/api/timetunes/analytics/by-day${query}`, { headers: await this.authHeadersAsync() });
		if (!response.ok) throw new Error('Failed to fetch time-by-day summary');
		return response.json();
	}

	/** Fire-and-forget Core Web Vitals beacon (production only; dev logs to console). */
	async reportWebVital(payload: {
		name: string;
		value: number;
		rating: string;
		id: string;
		navigationType?: string;
		path?: string;
	}): Promise<void> {
		try {
			await fetch(`${this.baseURL}/api/metrics/web-vitals`, {
				method: 'POST',
				headers: await this.authHeadersAsync({ 'Content-Type': 'application/json' }),
				body: JSON.stringify(payload),
				keepalive: true
			});
		} catch {
			// Metrics must not break the app.
		}
	}
}

/**
 * The default API client singleton.
 *
 * Auth token is injected lazily from the auth store on each request.
 * This import is safe in both browser and SSR contexts because the auth
 * store falls back to null when no Supabase session exists.
 */
export const apiClient = new APIClient(API_BASE_URL);
