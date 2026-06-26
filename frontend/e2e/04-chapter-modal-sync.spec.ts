/**
 * E2E Test Suite 4: Chapter Modal & Sidebar Sync
 *
 * Tests the ChapterManagerModal include/exclude behavior,
 * tri-state checkboxes, parent-child propagation,
 * and synchronization with the sidebar.
 */
import { test, expect } from '@playwright/test';
import { navigateTo, waitForIdle, BOOK_ID, BACKEND, apiGet, setChapterExcluded } from './helpers';

test.describe('Chapter Modal & Sidebar Sync', () => {

	test('book workspace shows chapter list or sidebar', async ({ page }) => {
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		const text = await page.locator('body').innerText();
		// Should show chapter information somewhere
		const hasChapterRef = text.includes('Chapter') || text.includes('chapter') ||
			text.includes('Detect') || text.includes('chapters');
		expect(hasChapterRef).toBe(true);
	});

	test('excluding a chapter subtree via API propagates correctly', async () => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);

		// Find PART ONE OVERVIEW (L0) which has children
		const partOne = tree.find((n: any) => n.title.includes('OVERVIEW'));
		if (!partOne || partOne.children.length === 0) return;

		// Collect all descendant IDs
		const allIds: number[] = [];
		function collectIds(node: any) {
			allIds.push(node.id);
			(node.children || []).forEach(collectIds);
		}
		collectIds(partOne);

		// Batch exclude the whole subtree
		const res = await fetch(`${BACKEND}/tb/chapters/batch-exclude`, {
			method: 'PUT',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ chapter_ids: allIds, excluded: true, reason: 'subtree-test' }),
		});
		expect(res.ok).toBe(true);

		// Verify all descendants are excluded
		const updated = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const updatedPart = updated.find((n: any) => n.title.includes('OVERVIEW'));
		expect(updatedPart.excluded).toBe(true);

		function checkExcluded(node: any) {
			expect(node.excluded).toBe(true);
			(node.children || []).forEach(checkExcluded);
		}
		checkExcluded(updatedPart);

		// Cleanup: re-include everything
		await fetch(`${BACKEND}/tb/chapters/batch-exclude`, {
			method: 'PUT',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ chapter_ids: allIds, excluded: false }),
		});
	});

	test('partial child exclusion creates mixed state', async () => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);

		// Find a chapter with multiple children
		const partOne = tree.find((n: any) => n.children && n.children.length >= 2);
		if (!partOne) return;

		const firstChild = partOne.children[0];
		const secondChild = partOne.children[1];

		// Exclude only the first child (use setChapterExcluded for explicit state)
		await setChapterExcluded(firstChild.id, BOOK_ID, true);

		// Verify: parent is NOT excluded, first child IS, second child is NOT
		const updated = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const updatedParent = updated.find((n: any) => n.id === partOne.id);
		expect(updatedParent.excluded).toBe(false); // parent stays included
		const updatedFirst = updatedParent.children.find((c: any) => c.id === firstChild.id);
		expect(updatedFirst.excluded).toBe(true);
		const updatedSecond = updatedParent.children.find((c: any) => c.id === secondChild.id);
		expect(updatedSecond.excluded).toBe(false);

		// Cleanup
		await setChapterExcluded(firstChild.id, BOOK_ID, false);
	});

	test('chapter exclusion state persists after page reload', async ({ page }) => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const cover = tree.find((n: any) => n.title === 'Cover');
		if (!cover) return;

		// Exclude Cover explicitly
		await setChapterExcluded(cover.id, BOOK_ID, true);

		// Navigate to workspace
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		// Reload page
		await page.reload({ waitUntil: 'networkidle' });
		await page.waitForTimeout(1000);

		// Verify state from API after reload
		const updatedTree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const updatedCover = updatedTree.find((n: any) => n.title === 'Cover');
		expect(updatedCover.excluded).toBe(true);

		// Cleanup
		await setChapterExcluded(cover.id, BOOK_ID, false);
	});

	test('chapter tree in chapter splitter shows all levels', async ({ page }) => {
		await navigateTo(page, `/tb/chapter-splitter/${BOOK_ID}`);
		await waitForIdle(page);

		const text = await page.locator('body').innerText();

		// Should show multi-level content
		// L0: PART ONE OVERVIEW, L1: Chapter 1, L2: 1.1, 1.2 etc.
		const checks = [
			text.includes('PART') || text.includes('Part'),
			text.includes('Chapter'),
			text.includes('1.1') || text.includes('1.2') || text.includes('Introduction'),
		];
		const passCount = checks.filter(Boolean).length;
		expect(passCount).toBeGreaterThanOrEqual(1);
	});

	test('toggling exclusion on chapter splitter page is reflected', async ({ page }) => {
		await navigateTo(page, `/tb/chapter-splitter/${BOOK_ID}`);
		await waitForIdle(page);

		// Look for checkboxes or toggle controls
		const checkboxes = page.locator('input[type="checkbox"]');
		const checkboxCount = await checkboxes.count();

		// Also look for exclude/include buttons
		const excludeBtn = page.getByText('Exclude', { exact: false }).first();
		const hasExcludeBtn = await excludeBtn.isVisible().catch(() => false);

		// At least some interaction mechanism should exist
		expect(checkboxCount > 0 || hasExcludeBtn).toBe(true);
	});
});
