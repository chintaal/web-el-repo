/**
 * Reconnaissance script — open the app, capture DOM snapshots of key pages.
 * Run with: npx playwright test e2e/recon.spec.ts
 */
import { test, expect } from '@playwright/test';

const API = 'http://localhost:8039';
const BOOK_ID = 12;

test('recon: capture home page structure', async ({ page }) => {
	await page.goto('/');
	await page.waitForLoadState('networkidle');
	await page.screenshot({ path: 'e2e/screenshots/home.png', fullPage: true });

	// Log page headings and buttons
	const headings = await page.locator('h1, h2, h3').allTextContents();
	console.log('HOME headings:', headings);
	const buttons = await page.locator('button').allTextContents();
	console.log('HOME buttons:', buttons.filter(b => b.trim()));
});

test('recon: capture book workspace', async ({ page }) => {
	await page.goto(`/tb/books/${BOOK_ID}`);
	await page.waitForLoadState('networkidle');
	await page.screenshot({ path: 'e2e/screenshots/book-workspace.png', fullPage: true });

	const headings = await page.locator('h1, h2, h3, h4').allTextContents();
	console.log('WORKSPACE headings:', headings);
	const buttons = await page.locator('button').allTextContents();
	console.log('WORKSPACE buttons:', buttons.filter(b => b.trim()));
});

test('recon: capture chapter splitter', async ({ page }) => {
	await page.goto(`/tb/books/${BOOK_ID}/chapter-splitter`);
	await page.waitForLoadState('networkidle');
	// Wait for chapters to load
	await page.waitForTimeout(3000);
	await page.screenshot({ path: 'e2e/screenshots/chapter-splitter.png', fullPage: true });

	const headings = await page.locator('h1, h2, h3, h4').allTextContents();
	console.log('SPLITTER headings:', headings);
	const buttons = await page.locator('button').allTextContents();
	console.log('SPLITTER buttons:', buttons.filter(b => b.trim()));
});

test('recon: capture auto-cutter', async ({ page }) => {
	await page.goto(`/tb/books/${BOOK_ID}/auto-cutter`);
	await page.waitForLoadState('networkidle');
	await page.waitForTimeout(2000);
	await page.screenshot({ path: 'e2e/screenshots/auto-cutter.png', fullPage: true });

	const headings = await page.locator('h1, h2, h3, h4').allTextContents();
	console.log('AUTO-CUTTER headings:', headings);
	const buttons = await page.locator('button').allTextContents();
	console.log('AUTO-CUTTER buttons:', buttons.filter(b => b.trim()));
});

test('recon: capture anki-builder', async ({ page }) => {
	await page.goto(`/tb/books/${BOOK_ID}/anki-builder`);
	await page.waitForLoadState('networkidle');
	await page.waitForTimeout(2000);
	await page.screenshot({ path: 'e2e/screenshots/anki-builder.png', fullPage: true });

	const headings = await page.locator('h1, h2, h3, h4').allTextContents();
	console.log('ANKI-BUILDER headings:', headings);
	const buttons = await page.locator('button').allTextContents();
	console.log('ANKI-BUILDER buttons:', buttons.filter(b => b.trim()));
});
