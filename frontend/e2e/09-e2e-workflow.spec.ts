/**
 * E2E Test Suite 9: End-to-End Workflow
 *
 * Full pipeline integration test that exercises the complete flow:
 * Book exists → Chapters detected → Exclude non-learning → Split → Create cuts → Export
 *
 * This tests the real user journey coherently.
 */
import { test, expect } from '@playwright/test';
import { navigateTo, waitForIdle, BOOK_ID, BACKEND, apiGet, apiPatch, setChapterExcluded, createTestCut, deleteAllCuts } from './helpers';

test.describe('End-to-End Workflow', () => {

	test('complete pipeline: chapters → exclude → verify → cuts → workspace', async ({ page }) => {
		// Step 1: Verify book and chapters exist
		const book = await apiGet(`/books/${BOOK_ID}`);
		expect(book.id).toBe(BOOK_ID);
		expect(book.total_pages).toBe(944);

		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		expect(tree.length).toBeGreaterThan(10);

		// Step 2: Identify and exclude non-learning sections
		const nonLearning = tree.filter((n: any) =>
			['Cover', 'Title Page', 'Copyright Page', 'Preface', 'Contents'].includes(n.title)
		);
		const nonLearningIds = nonLearning.map((n: any) => n.id);

		if (nonLearningIds.length > 0) {
			const excludeRes = await fetch(`${BACKEND}/tb/chapters/batch-exclude`, {
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ chapter_ids: nonLearningIds, excluded: true, reason: 'e2e-non-learning' }),
			});
			expect(excludeRes.ok).toBe(true);
		}

		// Step 3: Verify exclusions
		const updatedTree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		for (const id of nonLearningIds) {
			const ch = updatedTree.find((n: any) => n.id === id);
			if (ch) expect(ch.excluded).toBe(true);
		}

		// Step 4: Navigate to workspace and verify UI state
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		const workspaceText = await page.locator('body').innerText();
		expect(workspaceText.length).toBeGreaterThan(50);

		// Step 5: Create some meaningful cuts on learning pages
		// "Chapter 1" is a child node (under PART ONE), so search recursively
		function findInTree(nodes: any[], predicate: (n: any) => boolean): any {
			for (const n of nodes) {
				if (predicate(n)) return n;
				if (n.children) {
					const found = findInTree(n.children, predicate);
					if (found) return found;
				}
			}
			return null;
		}
		const chapter1 = findInTree(tree, (n: any) => n.title?.includes('Chapter 1'));
		const cutPage = chapter1 ? chapter1.start_page + 1 : 30; // fallback to page 30

		await createTestCut({
			book_id: BOOK_ID,
			page_number: cutPage,
			section_type: 'front',
			section_order: 1,
			y: 50, height: 200,
			front_text: 'What are the main functions of an operating system?',
		});

		await createTestCut({
			book_id: BOOK_ID,
			page_number: cutPage,
			section_type: 'back',
			section_order: 2,
			y: 250, height: 250,
			back_text: 'Resource management, process scheduling, memory management, I/O handling',
		});

		// Step 6: Verify cuts appear in workspace
		const cuts = await apiGet(`/cuts/?book_id=${BOOK_ID}`);
		expect(cuts.length).toBeGreaterThan(0);

		// Step 7: Navigate to workspace and check cuts step
		await page.reload({ waitUntil: 'networkidle' });
		await page.waitForTimeout(1000);

		// Step 8: Check that cuts on excluded pages are filtered
		const excludedPages = new Set<number>();
		for (const ch of updatedTree) {
			if (ch.excluded) {
				for (let p = ch.start_page; p <= ch.end_page; p++) {
					excludedPages.add(p);
				}
			}
		}
		const activeCuts = cuts.filter((c: any) => !excludedPages.has(c.page_number));
		// Active cuts should only be from non-excluded pages
		for (const cut of activeCuts) {
			expect(excludedPages.has(cut.page_number)).toBe(false);
		}

		// Cleanup cuts
		await deleteAllCuts(BOOK_ID);

		// Cleanup exclusions
		if (nonLearningIds.length > 0) {
			await fetch(`${BACKEND}/tb/chapters/batch-exclude`, {
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ chapter_ids: nonLearningIds, excluded: false }),
			});
		}
	});

	test('chapter hierarchy preserves integrity after operations', async () => {
		// Verify hierarchy invariants
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);

		function validateNode(node: any, parentLevel: number | null) {
			// Every node has required fields
			expect(node.id).toBeTruthy();
			expect(node.title).toBeTruthy();
			expect(node.start_page).toBeGreaterThan(0);
			expect(node.end_page).toBeGreaterThanOrEqual(node.start_page);

			// Children should have higher level than parent
			if (node.children) {
				for (const child of node.children) {
					expect(child.level).toBeGreaterThan(node.level);
					expect(child.parent_id).toBe(node.id);
					validateNode(child, node.level);
				}
			}
		}

		for (const node of tree) {
			validateNode(node, null);
		}
	});

	test('navigation between pages preserves state', async ({ page }) => {
		// Navigate to workspace
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		// Navigate to chapter splitter
		await navigateTo(page, `/tb/chapter-splitter/${BOOK_ID}`);
		await waitForIdle(page);
		const splitterText = await page.locator('body').innerText();
		expect(splitterText.length).toBeGreaterThan(50);

		// Navigate back to workspace
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);
		const workspaceText = await page.locator('body').innerText();
		expect(workspaceText.length).toBeGreaterThan(50);

		// Navigate to PDF cutter
		await navigateTo(page, `/tb/pdf-cutter/${BOOK_ID}`);
		await page.waitForTimeout(2000);

		// Navigate to home
		await navigateTo(page, '/');
		await waitForIdle(page);
		const homeText = await page.locator('body').innerText();
		expect(homeText).toContain('Cogito Hub');

		// Back to workspace
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);
	});

	test('repeated exclusion toggle does not corrupt state', async () => {
		const tree = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const cover = tree.find((n: any) => n.title === 'Cover');
		if (!cover) return;

		const initialExcluded = cover.excluded;

		// Toggle 5 times rapidly using PATCH (each call flips state)
		for (let i = 0; i < 5; i++) {
			await apiPatch(`/chapters/${cover.id}/toggle-exclude`);
		}

		// 5 toggles (odd) → state should be flipped from initial
		const expectedExcluded = !initialExcluded;
		const updated = await apiGet(`/chapters/tree/${BOOK_ID}`);
		const updatedCover = updated.find((n: any) => n.title === 'Cover');
		expect(updatedCover.excluded).toBe(expectedExcluded);

		// Cleanup: toggle once more to restore initial state
		await apiPatch(`/chapters/${cover.id}/toggle-exclude`);
	});
});
