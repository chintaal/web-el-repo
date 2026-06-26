/**
 * Shared Playwright helpers for Textbook Tools E2E tests.
 *
 * Provides common navigation, waiting, and assertion utilities
 * used across all test suites.
 */
import { type Page, expect } from '@playwright/test';

export const BACKEND = 'http://localhost:8039';
export const FRONTEND = 'http://localhost:5173';

// Book 12 is our test fixture: "Operating System Concepts" (944 pages)
export const BOOK_ID = 12;

/** Wait for the page to settle: network idle + no spinners */
export async function waitForIdle(page: Page, timeout = 15_000) {
	await page.waitForLoadState('networkidle', { timeout });
}

/** Navigate to a URL and wait for idle */
export async function navigateTo(page: Page, path: string) {
	await page.goto(path, { waitUntil: 'networkidle', timeout: 30_000 });
}

/** Click a button by its visible text */
export async function clickButton(page: Page, text: string) {
	await page.getByRole('button', { name: text }).click();
}

/** Get all visible text content on the page */
export async function getVisibleText(page: Page): Promise<string> {
	return page.locator('body').innerText();
}

/** Safely check if an element is visible */
export async function isVisible(page: Page, selector: string): Promise<boolean> {
	try {
		return await page.locator(selector).first().isVisible();
	} catch {
		return false;
	}
}

/** Wait for text to appear on page */
export async function waitForText(page: Page, text: string, timeout = 10_000) {
	await page.getByText(text).first().waitFor({ state: 'visible', timeout });
}

/** Direct backend API helper — bypasses frontend for setup/teardown */
export async function apiGet(path: string) {
	const res = await fetch(`${BACKEND}${path}`);
	if (!res.ok) throw new Error(`API GET ${path}: ${res.status}`);
	return res.json();
}

export async function apiPost(path: string, body?: any) {
	const res = await fetch(`${BACKEND}${path}`, {
		method: 'POST',
		headers: body ? { 'Content-Type': 'application/json' } : {},
		body: body ? JSON.stringify(body) : undefined,
	});
	if (!res.ok) throw new Error(`API POST ${path}: ${res.status}`);
	return res.json();
}

export async function apiPut(path: string, body: any) {
	const res = await fetch(`${BACKEND}${path}`, {
		method: 'PUT',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(body),
	});
	if (!res.ok) throw new Error(`API PUT ${path}: ${res.status}`);
	return res.json();
}

export async function apiDelete(path: string) {
	const res = await fetch(`${BACKEND}${path}`, { method: 'DELETE' });
	if (!res.ok) throw new Error(`API DELETE ${path}: ${res.status}`);
	return res.text();
}

export async function apiPatch(path: string, body?: any) {
	const res = await fetch(`${BACKEND}${path}`, {
		method: 'PATCH',
		headers: body ? { 'Content-Type': 'application/json' } : {},
		body: body ? JSON.stringify(body) : undefined,
	});
	if (!res.ok) throw new Error(`API PATCH ${path}: ${res.status}`);
	return res.json();
}

/**
 * Set chapter exclusion to a specific desired state.
 * The toggle-exclude endpoint is a PATCH that flips the current state,
 * so we check current state and only toggle if needed.
 */
export async function setChapterExcluded(chapterId: number, bookId: number, desired: boolean) {
	const tree = await apiGet(`/chapters/tree/${bookId}`);
	const chapter = findChapterInTree(tree, chapterId);
	if (!chapter) throw new Error(`Chapter ${chapterId} not found`);
	if (chapter.excluded !== desired) {
		await apiPatch(`/chapters/${chapterId}/toggle-exclude`);
	}
}

function findChapterInTree(nodes: any[], id: number): any {
	for (const n of nodes) {
		if (n.id === id) return n;
		if (n.children) {
			const found = findChapterInTree(n.children, id);
			if (found) return found;
		}
	}
	return null;
}

/** Create a cut with all required fields (x, y, width, height, page, type, etc.) */
export async function createTestCut(opts: {
	book_id: number;
	page_number: number;
	section_type?: string;
	section_order?: number;
	front_text?: string;
	back_text?: string;
	card_number?: number;
	y?: number;
	height?: number;
}) {
	const body = {
		book_id: opts.book_id,
		page_number: opts.page_number,
		x: 50,
		y: opts.y ?? 100,
		width: 500,
		height: opts.height ?? 200,
		section_type: opts.section_type ?? 'front',
		section_order: opts.section_order ?? 0,
		front_text: opts.front_text,
		back_text: opts.back_text,
	};
	const res = await fetch(`${BACKEND}/tb/cuts/`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(body),
	});
	if (!res.ok) {
		const text = await res.text();
		throw new Error(`Create cut failed: ${res.status} ${text}`);
	}
	return res.json();
}

/** Delete a cut by ID */
export async function deleteCut(cutId: number) {
	await fetch(`${BACKEND}/tb/cuts/${cutId}`, { method: 'DELETE' });
}

/** Delete all cuts for a book */
export async function deleteAllCuts(bookId: number) {
	await fetch(`${BACKEND}/tb/cuts/book/${bookId}`, { method: 'DELETE' });
}
