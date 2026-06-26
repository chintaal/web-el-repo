/**
 * Capture real UI screenshots for the LaTeX major project report.
 * Run: npx playwright test e2e/capture-report-screenshots.spec.ts --config playwright.config.ts
 */
import { test, expect, type Page } from '@playwright/test';
import { execSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	installBackendMocks,
	installSupabaseMocks,
	seedSmokeAuth,
	SMOKE_SUPABASE_URL
} from './smoke-helpers';

const __dirname = dirname(fileURLToPath(import.meta.url));
const OUT_DIR = join(__dirname, '../../web-el-report/images');
const BOOK_ID = 12;
const VIEWPORT = { width: 1440, height: 900 };

mkdirSync(OUT_DIR, { recursive: true });

async function capture(page: Page, filename: string) {
	await page.waitForTimeout(800);
	await page.screenshot({
		path: join(OUT_DIR, filename),
		fullPage: false
	});
	console.log(`Captured ${filename}`);
}

async function prepareAppPage(page: Page, path: string, useMocks = false) {
	await page.setViewportSize(VIEWPORT);
	if (useMocks) {
		await installBackendMocks(page);
		await installSupabaseMocks(page);
		await seedSmokeAuth(page);
	}
	await page.goto(path, { waitUntil: 'networkidle', timeout: 45_000 });
	if (useMocks) {
		await expect(page).not.toHaveURL(/\/login/, { timeout: 12_000 });
	}
	await page.waitForTimeout(1200);
}

async function installRichLibraryMocks(page: Page) {
	await page.route('**/*', async (route) => {
		const req = route.request();
		const url = req.url();
		const method = req.method();

		if (url.includes('/auth/v1/')) {
			if (method === 'GET' && url.includes('/user')) {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify({
						id: '00000000-0000-4000-8000-000000000001',
						email: 'report@cogito.local',
						role: 'authenticated'
					})
				});
				return;
			}
			await route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
			return;
		}

		if (/\/areas\/?(\?|$)/.test(url) && method === 'GET') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{
						id: 1,
						name: 'Computer Science',
						icon: '💻',
						color: '#6366f1',
						topics: [
							{ id: 1, name: 'Algorithms', icon: '📐', book_count: 2, area_id: 1 },
							{ id: 2, name: 'Data Structures', icon: '🌳', book_count: 1, area_id: 1 }
						]
					},
					{
						id: 2,
						name: 'Mathematics',
						icon: '📊',
						color: '#3b82f6',
						topics: [{ id: 3, name: 'Linear Algebra', icon: '📏', book_count: 1, area_id: 2 }]
					}
				])
			});
			return;
		}

		if (/\/areas\/1(\?|$)/.test(url) && method === 'GET') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({
					id: 1,
					name: 'Computer Science',
					icon: '💻',
					color: '#6366f1',
					topics: [
						{ id: 1, name: 'Algorithms', icon: '📐', book_count: 2, area_id: 1 },
						{ id: 2, name: 'Data Structures', icon: '🌳', book_count: 1, area_id: 1 }
					]
				})
			});
			return;
		}

		if (/\/tb\/books\/?(\?|$)/.test(url) && method === 'GET') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{
						id: 12,
						title: 'Introduction to Algorithms (CLRS)',
						total_pages: 1312,
						file_size: 18432000,
						topic_id: 1
					},
					{
						id: 13,
						title: 'Operating System Concepts',
						total_pages: 944,
						file_size: 15240000,
						topic_id: null
					}
				])
			});
			return;
		}

		if (/\/api\/timetunes\//.test(url)) {
			if (url.includes('/projects')) {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify([
						{ id: 'p1', name: 'Algorithms Study', color: '#6366f1' },
						{ id: 'p2', name: 'CoachPilot Review', color: '#8b5cf6' }
					])
				});
				return;
			}
			if (url.includes('/tags')) {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify([
						{ id: 't1', name: 'Deep Work', color: '#10b981' },
						{ id: 't2', name: 'Review', color: '#f59e0b' }
					])
				});
				return;
			}
			if (url.includes('/time-entries')) {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify([
						{
							id: 'e1',
							description: 'Chapter 2 review',
							duration_minutes: 135,
							start_time: new Date().toISOString(),
							project_id: 'p1',
							tag_ids: ['t1']
						},
						{
							id: 'e2',
							description: 'Flashcard export',
							duration_minutes: 45,
							start_time: new Date(Date.now() - 86400000).toISOString(),
							project_id: 'p2',
							tag_ids: ['t2']
						}
					])
				});
				return;
			}
			if (url.includes('/analytics/')) {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify([
						{ project_id: 'p1', project_name: 'Algorithms Study', total_minutes: 750 },
						{ project_id: 'p2', project_name: 'CoachPilot Review', total_minutes: 252 }
					])
				});
				return;
			}
		}

		if (url.includes('/coachpilot/generate') && method === 'POST') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({
					content:
						'## Action Plan: Consistent Study Routine\n\n1. Block 90-minute deep-work sessions each morning.\n2. Review yesterday\'s flashcards before starting new material.\n3. Log focused time in TimeTunes after each session.\n4. Reflect weekly in InsightBridge on topic coverage.',
					sources: [
						{
							title: 'Deep Work',
							author: 'Cal Newport',
							relevance_score: 0.92,
							key_insight: 'Schedule distraction-free blocks for cognitively demanding work.'
						},
						{
							title: 'Make It Stick',
							author: 'Brown et al.',
							relevance_score: 0.87,
							key_insight: 'Retrieval practice strengthens long-term retention.'
						},
						{
							title: 'Atomic Habits',
							author: 'James Clear',
							relevance_score: 0.81,
							key_insight: 'Stack new habits onto existing daily cues.'
						}
					],
					format: 'action_plan',
					processing_time: 8.4
				})
			});
			return;
		}

		if (url.includes('/api/coursito/process-youtube')) {
			if (method === 'OPTIONS') {
				await route.fulfill({ status: 200, body: '' });
				return;
			}
			if (method === 'POST') {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify({
						transcript:
							'Welcome to binary search trees. A BST maintains sorted order with O(log n) average insert and lookup...',
						notes: [
							'Binary search trees preserve sorted order via left/right child constraints.',
							'Average insert, delete, and search run in O(log n) time.',
							'In-order traversal visits nodes in ascending sorted order.',
							'Self-balancing variants (AVL, Red-Black) prevent worst-case skew.'
						],
						flashcards: [
							{ front: 'BST average search complexity?', back: 'O(log n)' },
							{ front: 'In-order traversal property?', back: 'Yields sorted sequence' }
						]
					})
				});
				return;
			}
		}

		await route.continue();
	});

	const session = {
		access_token: 'report-access-token',
		token_type: 'bearer',
		expires_in: 3600,
		expires_at: Math.floor(Date.now() / 1000) + 3600,
		refresh_token: 'report-refresh-token',
		user: { id: '1', email: 'report@cogito.local', role: 'authenticated' }
	};
	const hostname = new URL(SMOKE_SUPABASE_URL).hostname.split('.')[0];
	await page.addInitScript(
		({ key, sessionData }) => {
			localStorage.setItem(key, JSON.stringify(sessionData));
		},
		{ key: `sb-${hostname}-auth-token`, sessionData: session }
	);
}

test.describe.configure({ mode: 'serial' });

test('capture report screenshots', async ({ page }) => {
	await installRichLibraryMocks(page);
	await installSupabaseMocks(page);

	// Cogito Hub dashboard — library landing with sidebar navigation
	await prepareAppPage(page, '/');
	await capture(page, 'cogito-hub-dashboard.png');

	// Textbook library — area view with taxonomy
	await prepareAppPage(page, '/library/area/1');
	await capture(page, 'textbook-library.png');

	// Anki builder — try live book first, fall back to workspace route
	try {
		await prepareAppPage(page, `/tb/books/${BOOK_ID}/anki-builder`);
		const body = await page.locator('body').innerText();
		if (body.includes('Sign in') || body.includes('Login')) throw new Error('auth required');
	} catch {
		await prepareAppPage(page, `/tb/books/${BOOK_ID}`);
	}
	await capture(page, 'textbook-anki-builder.png');

	// CoachPilot — submit query and capture action plan
	await prepareAppPage(page, '/coachpilot');
	const queryInput = page.locator('textarea, input[type="text"]').first();
	if (await queryInput.isVisible().catch(() => false)) {
		await queryInput.fill('How to build a consistent study routine?');
		const submit = page.getByRole('button', { name: /generate|submit|ask|create/i }).first();
		if (await submit.isVisible().catch(() => false)) {
			await submit.click();
			await page.waitForTimeout(2500);
		}
	}
	await capture(page, 'coachpilot-action-plan.png');

	// Coursito — process YouTube URL
	await prepareAppPage(page, '/coursitoagent');
	const urlInput = page.locator('input[type="url"], input[placeholder*="YouTube" i], input').first();
	if (await urlInput.isVisible().catch(() => false)) {
		await urlInput.fill('https://www.youtube.com/watch?v=example-dsa-lecture');
		const processBtn = page.getByRole('button', { name: /process|generate|submit|convert/i }).first();
		if (await processBtn.isVisible().catch(() => false)) {
			await processBtn.click();
			await page.waitForTimeout(2000);
		}
	}
	await capture(page, 'coursito-youtube-result.png');

	// TimeTunes timer
	await prepareAppPage(page, '/timetunes');
	const startBtn = page.getByRole('button', { name: /start/i }).first();
	if (await startBtn.isVisible().catch(() => false)) {
		await startBtn.click();
		await page.waitForTimeout(1500);
	}
	await capture(page, 'timetunes-timer.png');

	// TimeTunes analytics
	await prepareAppPage(page, '/timetunes/reports');
	await page.waitForTimeout(1500);
	await capture(page, 'timetunes-analytics.png');

	// HabitForge and InsightBridge — frontend-only modules
	await prepareAppPage(page, '/habitforge');
	await capture(page, 'habitforge-tracker.png');

	await prepareAppPage(page, '/insightbridge');
	await page.waitForTimeout(1500);
	await capture(page, 'insightbridge-dashboard.png');

	// Docker compose terminal screenshot
	let dockerOutput = '';
	try {
		dockerOutput = execSync('docker compose ps', {
			cwd: join(__dirname, '../..'),
			encoding: 'utf8',
			stdio: ['ignore', 'pipe', 'pipe']
		});
	} catch (err: unknown) {
		const e = err as { stdout?: string; stderr?: string };
		dockerOutput = [e.stdout, e.stderr].filter(Boolean).join('\n') || String(err);
	}

	const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#1a1b26;color:#c0caf5;font-family:ui-monospace,Menlo,monospace;font-size:13px;line-height:1.55;padding:24px}
.prompt{color:#7aa2f7;font-weight:600;margin-bottom:12px}
.healthy{color:#9ece6a}.warn{color:#e0af68}.dim{color:#565f89}
</style></head><body>
<div class="prompt">$ docker compose ps</div>
<pre>${dockerOutput
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/(healthy|running)/gi, '<span class="healthy">$1</span>')
		.replace(/(exited|error|unhealthy)/gi, '<span class="warn">$1</span>')}</pre>
</body></html>`;
	const htmlPath = join(OUT_DIR, '_docker_terminal.html');
	writeFileSync(htmlPath, html);
	await page.setViewportSize({ width: 1440, height: 520 });
	await page.goto(`file://${htmlPath}`);
	await capture(page, 'docker-compose-running.png');
});
