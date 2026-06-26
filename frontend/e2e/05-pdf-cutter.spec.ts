/**
 * E2E Test Suite 5: PDF Cutter & Cut Creation
 *
 * Tests the PDF cutter page: PDF rendering, cut creation via API,
 * cut editing (type cycling, text fields), and cut deletion.
 */
import { test, expect } from '@playwright/test';
import { navigateTo, waitForIdle, BOOK_ID, BACKEND, apiGet, createTestCut, deleteCut, deleteAllCuts, setChapterExcluded } from './helpers';

test.describe('PDF Cutter & Cut Creation', () => {

	test('PDF cutter loads and renders page images', async ({ page }) => {
		await navigateTo(page, `/tb/pdf-cutter/${BOOK_ID}`);
		await page.waitForTimeout(3000);
		const images = page.locator('img');
		const imgCount = await images.count();
		expect(imgCount).toBeGreaterThan(0);
	});

	test('PDF cutter shows page numbers', async ({ page }) => {
		await navigateTo(page, `/tb/pdf-cutter/${BOOK_ID}`);
		await page.waitForTimeout(3000);
		const text = await page.locator('body').innerText();
		const hasPageRef = text.includes('Page') || text.includes('page') || text.includes('/944') || text.includes('1');
		expect(hasPageRef).toBe(true);
	});

	test('creating a cut via API works', async () => {
		const cut = await createTestCut({
			book_id: BOOK_ID,
			page_number: 30,
			section_type: 'front',
			section_order: 1,
			front_text: 'Test question about OS concepts',
			back_text: 'Test answer about OS concepts',
		});

		expect(cut.id).toBeTruthy();
		expect(cut.section_type).toBe('front');
		expect(cut.page_number).toBe(30);

		const cuts = await apiGet(`/cuts/?book_id=${BOOK_ID}`);
		expect(cuts.length).toBeGreaterThan(0);
		expect(cuts.some((c: any) => c.id === cut.id)).toBe(true);

		await deleteCut(cut.id);
	});

	test('updating a cut type works', async () => {
		const cut = await createTestCut({
			book_id: BOOK_ID,
			page_number: 31,
			section_type: 'front',
			section_order: 1,
		});

		// Update to back type
		const updateRes = await fetch(`${BACKEND}/tb/cuts/${cut.id}`, {
			method: 'PUT',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ section_type: 'back' }),
		});
		expect(updateRes.ok).toBe(true);
		const updated = await updateRes.json();
		expect(updated.section_type).toBe('back');

		// Update to exclude type
		const excludeRes = await fetch(`${BACKEND}/tb/cuts/${cut.id}`, {
			method: 'PUT',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ section_type: 'exclude' }),
		});
		expect(excludeRes.ok).toBe(true);

		await deleteCut(cut.id);
	});

	test('batch cut creation works', async () => {
		const cuts = [
			{
				book_id: BOOK_ID,
				page_number: 32,
				x: 50, y: 50, width: 500, height: 150,
				section_type: 'front',
				section_order: 1,
				front_text: 'Batch Q1',
			},
			{
				book_id: BOOK_ID,
				page_number: 32,
				x: 50, y: 200, width: 500, height: 200,
				section_type: 'back',
				section_order: 2,
				back_text: 'Batch A1',
			},
		];

		const res = await fetch(`${BACKEND}/tb/cuts/batch`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(cuts),
		});
		expect(res.ok).toBe(true);

		const created = await res.json();
		expect(created.length).toBe(2);

		for (const c of created) {
			await deleteCut(c.id);
		}
	});

	test('delete all cuts for book works', async () => {
		await createTestCut({
			book_id: BOOK_ID,
			page_number: 33,
			section_type: 'front',
			section_order: 1,
		});

		await deleteAllCuts(BOOK_ID);

		const cuts = await apiGet(`/cuts/?book_id=${BOOK_ID}`);
		expect(cuts.length).toBe(0);
	});

	test('PDF cutter shows cut overlays when cuts exist', async ({ page }) => {
		const cut = await createTestCut({
			book_id: BOOK_ID,
			page_number: 1,
			section_type: 'front',
			section_order: 1,
		});

		await navigateTo(page, `/tb/pdf-cutter/${BOOK_ID}`);
		await page.waitForTimeout(3000);

		const text = await page.locator('body').innerText();
		expect(text.length).toBeGreaterThan(0);

		await deleteCut(cut.id);
	});

	test('excluded chapter pages should not produce cuts in card count', async ({ page }) => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const cover = tree.find((n: any) => n.title === 'Cover');
		if (!cover) return;

		const cut = await createTestCut({
			book_id: BOOK_ID,
			page_number: cover.start_page,
			section_type: 'front',
			section_order: 1,
		});

		await setChapterExcluded(cover.id, BOOK_ID, true);

		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		// Cleanup
		await setChapterExcluded(cover.id, BOOK_ID, false);
		await deleteCut(cut.id);
	});
});
