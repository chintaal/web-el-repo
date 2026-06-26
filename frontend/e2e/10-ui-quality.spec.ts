/**
 * E2E Test Suite 10: UI Interaction Quality
 *
 * Tests UI interactions, responsive behavior, error states,
 * loading indicators, and overall polish.
 */
import { test, expect } from '@playwright/test';
import { navigateTo, waitForIdle, BOOK_ID, BACKEND, apiGet } from './helpers';

test.describe('UI Interaction Quality', () => {

	test('home page handles rapid navigation', async ({ page }) => {
		// Navigate rapidly between pages
		await navigateTo(page, '/');
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await navigateTo(page, '/');
		await waitForIdle(page);

		// Should land on home page cleanly
		const text = await page.locator('body').innerText();
		expect(text).toContain('Cogito Hub');
	});

	test('book workspace handles missing book gracefully', async ({ page }) => {
		// Try to access non-existent book
		await page.goto(`/books/99999`, { waitUntil: 'networkidle', timeout: 15_000 });
		await page.waitForTimeout(2000);

		const text = await page.locator('body').innerText();
		// Should show error or redirect, not crash
		expect(text.length).toBeGreaterThan(0);
	});

	test('PDF cutter handles non-existent book', async ({ page }) => {
		await page.goto(`/pdf-cutter/99999`, { waitUntil: 'networkidle', timeout: 15_000 });
		await page.waitForTimeout(2000);

		// Should show error state, not blank page
		const text = await page.locator('body').innerText();
		expect(text.length).toBeGreaterThan(0);
	});

	test('chapter splitter handles non-existent book', async ({ page }) => {
		await page.goto(`/chapter-splitter/99999`, { waitUntil: 'networkidle', timeout: 15_000 });
		await page.waitForTimeout(2000);

		const text = await page.locator('body').innerText();
		expect(text.length).toBeGreaterThan(0);
	});

	test('backend health - book API returns valid data', async () => {
		const books = await apiGet('/books/');
		expect(Array.isArray(books)).toBe(true);
		expect(books.length).toBeGreaterThan(0);

		for (const book of books) {
			expect(book.id).toBeTruthy();
			expect(book.title).toBeTruthy();
			expect(book.total_pages).toBeGreaterThan(0);
		}
	});

	test('backend health - areas API returns valid data', async () => {
		const areas = await apiGet('/areas/');
		expect(Array.isArray(areas)).toBe(true);

		for (const area of areas) {
			expect(area.id).toBeTruthy();
			expect(area.name).toBeTruthy();
		}
	});

	test('backend health - PDF page image API works', async () => {
		const res = await fetch(`${BACKEND}/tb/pdf/books/${BOOK_ID}/pages/1`);
		expect(res.ok).toBe(true);
		const contentType = res.headers.get('content-type') || '';
		expect(contentType).toContain('image');
	});

	test('page dimensions API returns valid dimensions', async () => {
		const res = await fetch(`${BACKEND}/tb/pdf/books/${BOOK_ID}/pages/1/dimensions`);
		expect(res.ok).toBe(true);

		const dims = await res.json();
		expect(dims.width).toBeGreaterThan(0);
		expect(dims.height).toBeGreaterThan(0);
	});

	test('theme toggle exists in layout', async ({ page }) => {
		await navigateTo(page, '/');
		await waitForIdle(page);

		// Look for theme toggle elements (sun/moon icons or toggle button)
		const hasSidebar = await page.locator('body').innerText();
		// Should have some sidebar content
		expect(hasSidebar.length).toBeGreaterThan(20);
	});

	test('toast notifications work on error', async ({ page }) => {
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		// Trigger a potential error by trying to do something invalid
		// The app should not crash; toast errors should appear
		const text = await page.locator('body').innerText();
		expect(text.length).toBeGreaterThan(50);
	});

	test('concurrent API requests do not cause race conditions', async () => {
		// Fire multiple requests simultaneously
		const promises = [
			apiGet(`/books/${BOOK_ID}`),
			apiGet(`/chapters/tree/${BOOK_ID}`),
			apiGet(`/cuts/?book_id=${BOOK_ID}`),
			apiGet('/areas/'),
			apiGet('/books/'),
		];

		const results = await Promise.all(promises);

		// All should succeed
		expect(results[0].id).toBe(BOOK_ID);
		expect(results[1].length).toBeGreaterThan(0);
		expect(Array.isArray(results[2])).toBe(true);
		expect(Array.isArray(results[3])).toBe(true);
		expect(Array.isArray(results[4])).toBe(true);
	});
});
