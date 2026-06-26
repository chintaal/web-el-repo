import { test, expect } from '@playwright/test';
import { appSurfaceMain, smokeLoadAppRoute, smokeLoadPublicRoute } from './smoke-helpers';

// Textbook Tools smoke suite — authenticated shell routes with mocked auth/API.

test('login page renders', async ({ page }) => {
	const monitors = await smokeLoadPublicRoute(page, '/login');
	await expect(page.getByRole('heading', { name: /Sign in|Create account/i })).toBeVisible();
	await monitors.assertClean();
});

test('library home renders areas and upload zone', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/');
	await expect(page.getByRole('heading', { name: 'Library' })).toBeVisible();
	await expect(appSurfaceMain(page)).toBeVisible();
	await monitors.assertClean();
});

test('library route redirects to home', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/library');
	await expect(page).toHaveURL(/\/$/);
	await expect(page.getByRole('heading', { name: 'Library' })).toBeVisible();
	await monitors.assertClean();
});

test('di-parser page renders', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/di-parser');
	await expect(page.getByText(/Document|Parse|Upload/i).first()).toBeVisible();
	await expect(appSurfaceMain(page)).toBeVisible();
	await monitors.assertClean();
});

test('command palette opens on library home', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/');
	await expect(page.getByRole('heading', { name: 'Library' })).toBeVisible();
	await expect(async () => {
		await page.keyboard.press('Meta+k');
		await expect(page.getByText('Go to Home')).toBeVisible({ timeout: 1000 });
	}).toPass();
	await expect(page.getByText('Toggle theme')).toBeVisible();
	await monitors.assertClean();
});
