import { defineConfig } from '@playwright/test';

// Self-contained smoke suite for the platform substrate (shell, ⌘K, surfaces)
// and the five product routes under (app). Auto-starts the dev server.
// /dev harness routes are auth-free; (app) routes use mocked Supabase + API
// (see e2e/smoke-helpers.ts) so no real backend or seed data is required.
// The full tb/scrapers e2e suite (playwright.config.ts) is separate.
const PORT = 5179;

// Fake Supabase project used only by the smoke dev server. Auth calls are
// intercepted in smoke-helpers.ts; this URL drives the localStorage key shape.
const SMOKE_SUPABASE_URL = 'http://localhost:54321';
const SMOKE_SUPABASE_ANON_KEY = 'smoke-anon-key';

export default defineConfig({
	testDir: './e2e',
	testMatch: /smoke\.spec\.ts/,
	timeout: 60_000,
	expect: { timeout: 10_000 },
	fullyParallel: false,
	retries: 0,
	workers: 1,
	reporter: [['list']],
	use: {
		baseURL: `http://localhost:${PORT}`,
		trace: 'on-first-retry'
	},
	projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
	webServer: {
		command: `VITE_API_URL=http://localhost:8039 VITE_SUPABASE_URL=${SMOKE_SUPABASE_URL} VITE_SUPABASE_ANON_KEY=${SMOKE_SUPABASE_ANON_KEY} npm run dev -- --port ${PORT}`,
		port: PORT,
		reuseExistingServer: !process.env.CI,
		timeout: 120_000
	}
});
