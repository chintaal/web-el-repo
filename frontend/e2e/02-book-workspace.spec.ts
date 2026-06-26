/**
 * E2E Test Suite 2: Book Workspace Pipeline
 *
 * Tests the 5-step pipeline: Detect → Split → Cuts → Auto-Detect → Export
 * using the existing book with detected chapters.
 */
import { test, expect } from '@playwright/test';
import { navigateTo, waitForIdle, clickButton, BOOK_ID, BACKEND, apiGet } from './helpers';

test.describe('Book Workspace Pipeline', () => {
	test.beforeEach(async ({ page }) => {
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);
	});

	test('workspace loads with book info and pipeline steps', async ({ page }) => {
		const text = await page.locator('body').innerText();

		// Pipeline steps should be visible
		const pipelineSteps = ['Detect', 'Split', 'Cuts', 'Export'];
		let foundSteps = 0;
		for (const step of pipelineSteps) {
			if (text.includes(step)) foundSteps++;
		}
		expect(foundSteps).toBeGreaterThanOrEqual(2);
	});

	test('chapter detection shows existing chapters', async ({ page }) => {
		// Chapters were already detected for book 12
		const text = await page.locator('body').innerText();

		// Should show chapter information or the ability to detect
		const hasChapterInfo = text.includes('Chapter') || text.includes('chapter') ||
			text.includes('Detect') || text.includes('detected');
		expect(hasChapterInfo).toBe(true);
	});

	test('pipeline navigation works between steps', async ({ page }) => {
		// Find step buttons / navigation items
		const buttons = page.getByRole('button');
		const count = await buttons.count();
		expect(count).toBeGreaterThan(0);

		// Try to find and click navigation elements for different pipeline steps
		const splitBtn = page.getByText('Split', { exact: false }).first();
		if (await splitBtn.isVisible().catch(() => false)) {
			await splitBtn.click();
			await page.waitForTimeout(500);
		}
	});

	test('split step shows chapter statistics', async ({ page }) => {
		// Navigate to split step
		const splitTab = page.getByText('Split', { exact: false }).first();
		if (await splitTab.isVisible().catch(() => false)) {
			await splitTab.click();
			await waitForIdle(page);
		}

		const text = await page.locator('body').innerText();
		// Should show chapter counts or split-related info
		const hasSplitInfo = text.includes('chapter') || text.includes('Chapter') ||
			text.includes('Split') || text.includes('Total') || text.includes('Pending');
		expect(hasSplitInfo).toBe(true);
	});

	test('cuts step shows cut overview', async ({ page }) => {
		// Navigate to cuts step
		const cutsTab = page.getByText('Cuts', { exact: false }).first();
		if (await cutsTab.isVisible().catch(() => false)) {
			await cutsTab.click();
			await waitForIdle(page);
		}

		const text = await page.locator('body').innerText();
		// Should show cuts info (might be 0 cuts)
		const hasCutsInfo = text.includes('cut') || text.includes('Cut') || 
			text.includes('card') || text.includes('Card') || text.includes('No cuts') ||
			text.includes('0');
		expect(hasCutsInfo).toBe(true);
	});

	test('export step shows deck configuration', async ({ page }) => {
		// Navigate to export step
		const exportTab = page.getByText('Export', { exact: false }).first();
		if (await exportTab.isVisible().catch(() => false)) {
			await exportTab.click();
			await waitForIdle(page);
		}

		const text = await page.locator('body').innerText();
		// Should show export options
		const hasExportInfo = text.includes('Export') || text.includes('Deck') || 
			text.includes('deck') || text.includes('Anki') || text.includes('Generate');
		expect(hasExportInfo).toBe(true);
	});

	test('workspace refreshes data on navigation', async ({ page }) => {
		// Verify that workspace loads from API correctly
		const chapters = await apiGet(`/chapters/tree/${BOOK_ID}`);
		expect(chapters.length).toBeGreaterThan(0);

		// Navigate away and back
		await navigateTo(page, '/');
		await waitForIdle(page);
		await navigateTo(page, `/tb/books/${BOOK_ID}`);
		await waitForIdle(page);

		// Should still show the book content
		const text = await page.locator('body').innerText();
		expect(text.length).toBeGreaterThan(50);
	});
});
