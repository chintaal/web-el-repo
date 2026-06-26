/**
 * Shared helpers for the platform smoke suite (frontend/e2e/smoke.spec.ts).
 *
 * Keeps app-route tests backend-free by mocking Supabase auth + REST responses,
 * and provides console / request-failure monitors for CI-safe load assertions.
 */
import { type ConsoleMessage, type Page, type Request, expect } from '@playwright/test';

/** Must match VITE_SUPABASE_URL in playwright.smoke.config.ts webServer env. */
export const SMOKE_SUPABASE_URL = 'http://localhost:54321';

const MOCK_USER = {
	id: '00000000-0000-4000-8000-000000000001',
	aud: 'authenticated',
	role: 'authenticated',
	email: 'smoke@test.local',
	email_confirmed_at: '2020-01-01T00:00:00.000Z',
	app_metadata: { provider: 'email', providers: ['email'] },
	user_metadata: {},
	created_at: '2020-01-01T00:00:00.000Z',
	updated_at: '2020-01-01T00:00:00.000Z'
};

function mockSession() {
	const expiresAt = Math.floor(Date.now() / 1000) + 3600;
	return {
		access_token: 'smoke-access-token',
		token_type: 'bearer',
		expires_in: 3600,
		expires_at: expiresAt,
		refresh_token: 'smoke-refresh-token',
		user: MOCK_USER
	};
}

function supabaseStorageKey(url: string): string {
	const hostname = new URL(url).hostname.split('.')[0];
	return `sb-${hostname}-auth-token`;
}

/** Fulfill backend REST calls with empty but successful payloads. */
export async function installBackendMocks(page: Page) {
	const json = (body: unknown, status = 200) =>
		page.route('**/*', async (route) => {
			const req = route.request();
			const url = req.url();

			// Only mock our API paths — let Vite/Svelte assets through.
			const isApi =
				/(^|\/)areas(\/|\?|$)/.test(url) ||
				/(^|\/)topics(\/|\?|$)/.test(url) ||
				/(^|\/)tb\/books(\/|\?|$)/.test(url) ||
				/\/api\/(coachpilot|coursito|timetunes)(\/|\?|$)/.test(url);

			if (!isApi) {
				await route.continue();
				return;
			}

			if (req.method() === 'GET') {
				await route.fulfill({
					status,
					contentType: 'application/json',
					body: JSON.stringify(Array.isArray(body) ? body : body)
				});
				return;
			}

			await route.fulfill({
				status,
				contentType: 'application/json',
				body: JSON.stringify(typeof body === 'object' && body !== null && !Array.isArray(body) ? body : {})
			});
		});

	await json([]);
}

/** Stub Supabase auth endpoints so getUser()/refresh succeed without a real project. */
export async function installSupabaseMocks(page: Page) {
	await page.route('**/auth/v1/**', async (route) => {
		const url = route.request().url();
		const method = route.request().method();

		if (method === 'GET' && url.includes('/user')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify(MOCK_USER)
			});
			return;
		}

		if (method === 'POST' && url.includes('/token')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify(mockSession())
			});
			return;
		}

		await route.fulfill({
			status: 200,
			contentType: 'application/json',
			body: '{}'
		});
	});
}

/** Seed a persisted Supabase session before the app bootstraps auth. */
export async function seedSmokeAuth(page: Page) {
	const session = mockSession();
	const storageKey = supabaseStorageKey(SMOKE_SUPABASE_URL);

	await page.addInitScript(
		({ key, sessionData }) => {
			localStorage.setItem(key, JSON.stringify(sessionData));
		},
		{ key: storageKey, sessionData: session }
	);
}

export type SmokeMonitors = {
	consoleErrors: string[];
	requestFailures: string[];
	assertClean: () => Promise<void>;
};

/** Track console errors and unhandled request failures for a page load. */
export function attachSmokeMonitors(page: Page): SmokeMonitors {
	const consoleErrors: string[] = [];
	const requestFailures: string[] = [];

	const onConsole = (msg: ConsoleMessage) => {
		if (msg.type() !== 'error') return;
		consoleErrors.push(msg.text());
	};

	const onRequestFailed = (request: Request) => {
		const failure = request.failure();
		if (failure?.errorText === 'net::ERR_ABORTED') return;
		requestFailures.push(`${request.method()} ${request.url()} — ${failure?.errorText ?? 'failed'}`);
	};

	page.on('console', onConsole);
	page.on('requestfailed', onRequestFailed);

	return {
		consoleErrors,
		requestFailures,
		assertClean: async () => {
			// Brief settle so late async handlers surface.
			await page.waitForTimeout(300);
			expect(
				consoleErrors,
				`console errors on ${page.url()}:\n${consoleErrors.join('\n')}`
			).toEqual([]);
			expect(
				requestFailures,
				`request failures on ${page.url()}:\n${requestFailures.join('\n')}`
			).toEqual([]);
		}
	};
}

/** Load a public /dev harness route with load monitors attached. */
export async function smokeLoadPublicRoute(page: Page, path: string): Promise<SmokeMonitors> {
	const monitors = attachSmokeMonitors(page);
	await page.goto(path);
	return monitors;
}

/** Center surface `<main>` inside the (app) three-zone shell (not the sidebar inset). */
export function appSurfaceMain(page: Page) {
	return page.locator('main.flex.flex-1.flex-col.overflow-y-auto');
}

/** Load an authenticated (app) route with auth + API mocks; monitors attached. */
export async function smokeLoadAppRoute(page: Page, path: string): Promise<SmokeMonitors> {
	await installBackendMocks(page);
	await installSupabaseMocks(page);
	await seedSmokeAuth(page);

	const monitors = attachSmokeMonitors(page);
	await page.goto(path);
	// Wait out the auth guard redirect cycle when hydration is slow.
	await expect(page).not.toHaveURL(/\/login/, { timeout: 10_000 });
	return monitors;
}
