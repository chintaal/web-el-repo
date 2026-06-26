import { test, expect } from '@playwright/test';
import { appSurfaceMain, smokeLoadAppRoute, smokeLoadPublicRoute } from './smoke-helpers';

// Textbook Tools smoke suite — authenticated shell routes with mocked auth/API.

test('login page renders', async ({ page }) => {
	const monitors = await smokeLoadPublicRoute(page, '/login');
	await expect(page.getByRole('heading', { name: /Welcome back|Create account|Reset password/i })).toBeVisible();
	await monitors.assertClean();
});

test('home renders the Cogito Hub dashboard', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/');
	await expect(page.getByRole('heading', { name: 'Cogito Hub', exact: true })).toBeVisible();
	await expect(appSurfaceMain(page)).toBeVisible();
	await monitors.assertClean();
});

test('library page renders areas and upload zone', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/library');
	await expect(page.getByRole('heading', { name: 'Library', exact: true })).toBeVisible();
	await expect(appSurfaceMain(page)).toBeVisible();
	await monitors.assertClean();
});

test('di-parser page renders', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/di-parser');
	await expect(page.getByText(/Document|Parse|Upload/i).first()).toBeVisible();
	await expect(appSurfaceMain(page)).toBeVisible();
	await monitors.assertClean();
});

test('command palette opens on home', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/');
	await expect(page.getByRole('heading', { name: 'Cogito Hub', exact: true })).toBeVisible();
	await expect(async () => {
		await page.keyboard.press('Meta+k');
		await expect(page.getByText('Go to Home')).toBeVisible({ timeout: 1000 });
	}).toPass();
	await expect(page.getByText('Toggle theme')).toBeVisible();
	await monitors.assertClean();
});

// Cogito Apps — CoachPilot, Coursito, TimeTunes. Regression coverage for a bug
// where clicking these sidebar links threw at runtime (missing dependency /
// crashed backend import); these load the route directly *and* via sidebar
// click so both the route and the nav wiring are covered.

test('coachpilot page renders with no console or request errors', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/coachpilot');
	await expect(page.getByRole('heading', { name: 'Coachpilot' })).toBeVisible();
	await expect(page.getByRole('button', { name: /Action Plan/i })).toBeVisible();
	await monitors.assertClean();
});

test('coursito page renders with no console or request errors', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/coursitoagent');
	await expect(page.getByRole('heading', { name: 'Coursito Agent' })).toBeVisible();
	await expect(page.getByPlaceholder(/youtube\.com/i)).toBeVisible();
	await monitors.assertClean();
});

test('timetunes page renders with no console or request errors', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/timetunes');
	await expect(page.getByRole('heading', { name: 'TimeTunes' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Start' })).toBeVisible();
	await monitors.assertClean();
});

test('sidebar navigation to each Cogito app works without errors', async ({ page }) => {
	const monitors = await smokeLoadAppRoute(page, '/');
	await expect(page.getByRole('heading', { name: 'Cogito Hub', exact: true })).toBeVisible();

	for (const { label, heading } of [
		{ label: 'CoachPilot', heading: 'Coachpilot' },
		{ label: 'Coursito', heading: 'Coursito Agent' },
		{ label: 'TimeTunes', heading: 'TimeTunes' }
	]) {
		await page.getByRole('button', { name: label, exact: true }).click();
		await expect(page.getByRole('heading', { name: heading })).toBeVisible();
	}

	await monitors.assertClean();
});
