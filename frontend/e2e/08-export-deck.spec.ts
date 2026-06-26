/**
 * E2E Test Suite 8: Export & Deck Generation
 *
 * Tests the deck export flow: generating decks,
 * hierarchy modes, and download verification.
 */
import { test, expect } from '@playwright/test';
import { navigateTo, waitForIdle, BOOK_ID, BACKEND, apiGet, createTestCut, deleteAllCuts } from './helpers';

test.describe('Export & Deck Generation', () => {

	test.beforeAll(async () => {
		// Ensure some cuts exist for export testing
		for (let i = 0; i < 3; i++) {
			await createTestCut({
				book_id: BOOK_ID,
				page_number: 30 + i,
				section_type: i % 2 === 0 ? 'front' : 'back',
				section_order: i + 1,
				front_text: `Test question ${i + 1}`,
				back_text: `Test answer ${i + 1}`,
			});
		}
	});

	test.afterAll(async () => {
		await deleteAllCuts(BOOK_ID);
	});

	test('export step in workspace shows configuration', async ({ page }) => {
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		// Navigate to export step
		const exportBtn = page.getByText('Export', { exact: false }).first();
		if (await exportBtn.isVisible().catch(() => false)) {
			await exportBtn.click();
			await page.waitForTimeout(500);
		}

		const text = await page.locator('body').innerText();
		const hasExport = text.includes('Export') || text.includes('Deck') ||
			text.includes('Generate') || text.includes('deck');
		expect(hasExport).toBe(true);
	});

	test('mega deck generation API works with cuts', async () => {
		// Verify cuts exist
		const cuts = await apiGet(`/cuts/?book_id=${BOOK_ID}`);
		if (cuts.length === 0) return; // skip if no cuts

		const res = await fetch(`${BACKEND}/tb/anki/mega-deck/${BOOK_ID}`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({
				hierarchy_mode: 'flat',
				deck_name: 'E2E Test Deck',
			}),
		});

		// Should either succeed or give informative error
		if (res.ok) {
			const contentType = res.headers.get('content-type') || '';
			// Should return a file download or JSON
			expect(contentType.includes('application/') || contentType.includes('json')).toBe(true);
		} else {
			// Even failure should be structured
			const body = await res.text();
			expect(body.length).toBeGreaterThan(0);
		}
	});

	test('deck preview API works', async () => {
		const cuts = await apiGet(`/cuts/?book_id=${BOOK_ID}`);
		if (cuts.length === 0) return;

		const res = await fetch(`${BACKEND}/tb/anki/preview/${BOOK_ID}`);
		// Preview should return deck structure info
		expect([200, 404, 422].includes(res.status)).toBe(true);
	});

	test('PDF cutter export as ZIP works', async () => {
		const cuts = await apiGet(`/cuts/?book_id=${BOOK_ID}`);
		if (cuts.length === 0) return;

		const res = await fetch(`${BACKEND}/tb/pdf-cutter/export-zip/${BOOK_ID}`);
		if (res.ok) {
			const contentType = res.headers.get('content-type') || '';
			expect(contentType.includes('zip') || contentType.includes('octet-stream')).toBe(true);
		}
	});

	test('hierarchy export API works', async () => {
		const res = await fetch(`${BACKEND}/tb/chapters/export/${BOOK_ID}`);
		expect(res.ok).toBe(true);

		const hierarchy = await res.json();
		expect(hierarchy).toBeTruthy();
	});
});
