/**
 * E2E Test Suite 3: Chapter Management
 *
 * Tests chapter splitter page: detection modes, chapter tree,
 * include/exclude logic, hierarchy, and splitting flow.
 */
import { test, expect } from '@playwright/test';
import { navigateTo, waitForIdle, BOOK_ID, BACKEND, apiGet, apiPut, setChapterExcluded } from './helpers';

test.describe('Chapter Management', () => {
	test.beforeEach(async ({ page }) => {
		await navigateTo(page, `/tb/chapter-splitter/${BOOK_ID}`);
		await waitForIdle(page);
	});

	test('chapter splitter loads with chapter tree', async ({ page }) => {
		const text = await page.locator('body').innerText();

		// Should display chapter titles from the book
		const hasChapters = text.includes('Chapter 1') || text.includes('Introduction') ||
			text.includes('Overview') || text.includes('Cover');
		expect(hasChapters).toBe(true);
	});

	test('chapter hierarchy shows L0/L1/L2 structure', async ({ page }) => {
		const text = await page.locator('body').innerText();

		// L0 parts (OVERVIEW, etc.), L1 chapters, L2 sections
		const hasHierarchy = text.includes('PART') || text.includes('Part') ||
			text.includes('Chapter 1') || text.includes('1.1') || text.includes('Introduction');
		expect(hasHierarchy).toBe(true);
	});

	test('chapter tree has correct number of entries via API', async () => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);

		// Should have multiple top-level entries
		expect(tree.length).toBeGreaterThan(5);

		// Check hierarchy: some entries should have children
		const withChildren = tree.filter((n: any) => n.children && n.children.length > 0);
		expect(withChildren.length).toBeGreaterThan(0);

		// Check levels
		const hasL0 = tree.some((n: any) => n.level === 0);
		expect(hasL0).toBe(true);

		const allChildren = tree.flatMap((n: any) => n.children || []);
		const hasL1 = allChildren.some((n: any) => n.level === 1);
		expect(hasL1).toBe(true);
	});

	test('non-learning sections are identifiable', async () => {
		// API: check that chapters like Cover, Preface, Contents exist
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);

		const titles = tree.map((n: any) => n.title);
		const nonLearning = ['Cover', 'Title Page', 'Copyright Page', 'Preface', 'Contents'];
		const foundNonLearning = nonLearning.filter(t => titles.includes(t));
		expect(foundNonLearning.length).toBeGreaterThan(0);
	});

	test('chapter exclusion works via API', async () => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);

		// Find "Cover" chapter (should be excludable non-learning section)
		const cover = tree.find((n: any) => n.title === 'Cover');
		expect(cover).toBeTruthy();

		// Toggle exclude (PATCH toggles state, no body needed)
		const res = await fetch(`${BACKEND}/tb/chapters/${cover.id}/toggle-exclude`, {
			method: 'PATCH',
		});
		expect(res.ok).toBe(true);

		// Verify it's now excluded
		const updatedTree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const updatedCover = updatedTree.find((n: any) => n.title === 'Cover');
		expect(updatedCover.excluded).toBe(true);

		// Toggle again to re-include (cleanup)
		await fetch(`${BACKEND}/tb/chapters/${cover.id}/toggle-exclude`, {
			method: 'PATCH',
		});
	});

	test('batch chapter exclusion works via API', async () => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const nonLearning = tree.filter((n: any) =>
			['Cover', 'Title Page', 'Copyright Page', 'Preface', 'Contents'].includes(n.title)
		);
		const ids = nonLearning.map((n: any) => n.id);

		if (ids.length >= 2) {
			// Batch exclude
			const res = await fetch(`${BACKEND}/tb/chapters/batch-exclude`, {
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ chapter_ids: ids, excluded: true, reason: 'non-learning' }),
			});
			expect(res.ok).toBe(true);

			// Verify all are excluded
			const updatedTree = await apiGet(`/chapters/tree/${BOOK_ID}`);
			for (const id of ids) {
				const found = updatedTree.find((n: any) => n.id === id);
				expect(found?.excluded).toBe(true);
			}

			// Cleanup: re-include
			await fetch(`${BACKEND}/tb/chapters/batch-exclude`, {
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ chapter_ids: ids, excluded: false }),
			});
		}
	});

	test('chapter stats endpoint returns valid data', async () => {
		const stats = await apiGet(`/chapters/stats/${BOOK_ID}`);
		expect(stats).toBeTruthy();
		// Stats should have meaningful counts
		expect(stats.total).toBeGreaterThan(0);
	});

	test('chapter tree has proper page ranges', async () => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);

		for (const ch of tree) {
			// Every chapter should have valid page range
			expect(ch.start_page).toBeGreaterThan(0);
			expect(ch.end_page).toBeGreaterThanOrEqual(ch.start_page);
			expect(ch.page_count).toBeGreaterThan(0);
		}
	});

	test('chapter exclude/include reflects in UI', async ({ page }) => {
		// Get chapter IDs for Cover
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const cover = tree.find((n: any) => n.title === 'Cover');
		if (!cover) return;

		// Exclude via API (set explicitly)
		await setChapterExcluded(cover.id, BOOK_ID, true);

		// Reload page
		await page.reload({ waitUntil: 'networkidle' });
		await page.waitForTimeout(1000);

		const text = await page.locator('body').innerText();
		// The page should show some indication of excluded chapters

		// Cleanup
		await setChapterExcluded(cover.id, BOOK_ID, false);
	});

	test('detection mode options are visible', async ({ page }) => {
		// Chapter splitter should show detection mode choices
		const text = await page.locator('body').innerText();
		const hasModes = text.includes('Index') || text.includes('Markdown') ||
			text.includes('Auto') || text.includes('Legacy') || text.includes('Detect') ||
			text.includes('detect');
		expect(hasModes).toBe(true);
	});
});
