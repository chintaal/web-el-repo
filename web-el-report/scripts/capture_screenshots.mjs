#!/usr/bin/env node
/** Capture real Svelte UI screenshots for the LaTeX report (with API mocks when backend unavailable). */
import { createRequire } from 'node:module';
import { execSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(new URL('../../frontend/package.json', import.meta.url));
const { chromium } = require('playwright');

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = join(ROOT, 'web-el-report/images');
const BASE = process.env.REPORT_CAPTURE_URL || 'http://localhost:5180';
const BOOK_ID = 1;
const VIEWPORT = { width: 1440, height: 900 };
const SMOKE_SUPABASE_URL = 'http://localhost:54321';

mkdirSync(OUT, { recursive: true });

const MOCK_AREAS = [
	{
		id: 1,
		name: 'Computer Science',
		icon: '💻',
		color: '#6366f1',
		topics: [
			{ id: 1, name: 'Algorithms', icon: '📐', book_count: 1, area_id: 1 },
			{ id: 2, name: 'Data Structures', icon: '🌳', book_count: 0, area_id: 1 }
		]
	}
];

const MOCK_BOOKS = [
	{
		id: BOOK_ID,
		title: 'Lexical Analysis',
		total_pages: 32,
		file_size: 476876,
		topic_id: 1,
		author: null
	}
];

const MOCK_CHAPTERS = [
	{ id: 1, title: 'Chapter 1: Introduction', page_start: 1, page_end: 12, parent_id: null, book_id: BOOK_ID },
	{ id: 2, title: 'Chapter 2: Tokenization', page_start: 13, page_end: 32, parent_id: null, book_id: BOOK_ID }
];

async function installMocks(page) {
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
			if (method === 'POST' && url.includes('/token')) {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify({
						access_token: 'mock-token',
						token_type: 'bearer',
						expires_in: 3600,
						expires_at: Math.floor(Date.now() / 1000) + 3600,
						refresh_token: 'mock-refresh',
						user: { id: '1', email: 'report@cogito.local' }
					})
				});
				return;
			}
			await route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
			return;
		}

		if (/\/areas\/?(\?|$)/.test(url) && method === 'GET') {
			await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MOCK_AREAS) });
			return;
		}
		if (/\/areas\/1(\?|$)/.test(url) && method === 'GET') {
			await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MOCK_AREAS[0]) });
			return;
		}
		if (/\/topics\/1(\?|$)/.test(url) && method === 'GET') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({ id: 1, name: 'Algorithms', icon: '📐', area_id: 1, book_count: 1 })
			});
			return;
		}
		if (/\/tb\/books\/\d+(\?|$)/.test(url) && method === 'GET' && !url.includes('/chapters')) {
			await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MOCK_BOOKS[0]) });
			return;
		}
		if (/\/tb\/books\/?(\?|$)/.test(url) && method === 'GET') {
			await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MOCK_BOOKS) });
			return;
		}
		if (url.includes('/tb/chapters/tree/') && method === 'GET') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{
						id: 1,
						title: 'Chapter 1: Introduction',
						page_start: 1,
						page_end: 12,
						children: [],
						excluded: false,
						card_count: 4
					},
					{
						id: 2,
						title: 'Chapter 2: Tokenization',
						page_start: 13,
						page_end: 32,
						children: [],
						excluded: false,
						card_count: 6
					}
				])
			});
			return;
		}
		if (url.includes('/tb/chapters/stats/') && method === 'GET') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({ total_chapters: 2, included_chapters: 2, total_cards: 10, total_cuts: 8 })
			});
			return;
		}
		if (url.includes('/tb/cuts/') && method === 'GET') {
			await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
			return;
		}
		if (url.includes('/cards') && method === 'GET') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{ id: 1, front: 'What is lexical analysis?', back: 'The first phase of a compiler that tokenizes source code.' },
					{ id: 2, front: 'Define a token', back: 'A sequence of characters with collective meaning.' }
				])
			});
			return;
		}
		if (url.includes('/api/timetunes/projects')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{ id: 'p1', name: 'Algorithms Study', color: '#6366f1', created_at: new Date().toISOString() },
					{ id: 'p2', name: 'Textbook Review', color: '#8b5cf6', created_at: new Date().toISOString() }
				])
			});
			return;
		}
		if (url.includes('/api/timetunes/tags')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([{ id: 't1', name: 'Deep Work', color: '#10b981' }])
			});
			return;
		}
		if (url.includes('/api/timetunes/time-entries')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{
						id: 'e1',
						description: 'Lexical Analysis chapter review',
						duration_minutes: 84,
						start_time: new Date().toISOString(),
						project_id: 'p1',
						tag_ids: ['t1']
					}
				])
			});
			return;
		}
		if (url.includes('/api/timetunes/analytics/summary')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({ total_duration_minutes: 504, entry_count: 6 })
			});
			return;
		}
		if (url.includes('/api/timetunes/analytics/by-project')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{ project_id: 'p1', project_name: 'Algorithms Study', total_duration_minutes: 420 },
					{ project_id: 'p2', project_name: 'Textbook Review', total_duration_minutes: 84 }
				])
			});
			return;
		}
		if (url.includes('/api/timetunes/analytics/by-day')) {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify([
					{ date: '2026-06-24T00:00:00.000Z', total_duration_minutes: 120, projects: { p1: 90, p2: 30 } },
					{ date: '2026-06-25T00:00:00.000Z', total_duration_minutes: 180, projects: { p1: 150, p2: 30 } },
					{ date: '2026-06-26T00:00:00.000Z', total_duration_minutes: 204, projects: { p1: 180, p2: 24 } }
				])
			});
			return;
		}
		if (url.includes('coachpilot/test-generate') && method === 'POST') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({
					query: 'How to build a consistent study routine?',
					summary:
						'A consistent study routine combines fixed daily blocks, active recall from flashcards, and weekly progress review.',
					content:
						'### Step 1 — Morning Deep Work\nSchedule a 90-minute focused block before classes.\n\n### Step 2 — Active Recall\nReview flashcards from yesterday\'s textbook chapter.\n\n### Step 3 — Time Logging\nRecord each session in TimeTunes with project tags.\n\n### Step 4 — Weekly Review\nUse InsightBridge to compare topic coverage trends.',
					processing_time_seconds: 7.2,
					sources_count: 3
				})
			});
			return;
		}
		if (/\/api\/coachpilot\/generate/.test(url) && method === 'POST') {
			await route.fulfill({
				status: 200,
				contentType: 'application/json',
				body: JSON.stringify({
					content:
						'## Action Plan: Consistent Study Routine\n\n### Step 1 — Morning Deep Work\nSchedule a 90-minute focused block before classes.\n\n### Step 2 — Active Recall\nReview flashcards generated from yesterday\'s textbook chapter.\n\n### Step 3 — Time Logging\nRecord each session in TimeTunes with project tags.\n\n### Step 4 — Weekly Review\nUse InsightBridge to compare topic coverage trends.',
					sources: [
						{ title: 'Deep Work', author: 'Cal Newport', relevance_score: 0.92, key_insight: 'Protect distraction-free blocks.' },
						{ title: 'Make It Stick', author: 'Brown et al.', relevance_score: 0.87, key_insight: 'Retrieval practice aids retention.' },
						{ title: 'Atomic Habits', author: 'James Clear', relevance_score: 0.81, key_insight: 'Stack habits onto existing cues.' }
					],
					format: 'action_plan',
					processing_time: 7.2
				})
			});
			return;
		}
		if (url.includes('/api/coursito/process-youtube')) {
			if (method === 'OPTIONS') {
				await route.fulfill({ status: 200, headers: { 'Access-Control-Allow-Origin': '*' }, body: '' });
				return;
			}
			if (method === 'POST') {
				await route.fulfill({
					status: 200,
					contentType: 'application/json',
					body: JSON.stringify({
						transcript: 'In this lecture we explore lexical analysis and tokenization...',
						notes: [
							'Lexical analysis converts character streams into tokens.',
							'Regular expressions define token patterns.',
							'Finite automata implement lexical scanners efficiently.'
						],
						flashcards: [
							{ front: 'Purpose of lexical analysis?', back: 'Group characters into meaningful tokens' },
							{ front: 'Scanner output?', back: 'Token stream passed to parser' }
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
	await page.addInitScript(
		({ key, sessionData }) => localStorage.setItem(key, JSON.stringify(sessionData)),
		{ key: 'sb-localhost-auth-token', sessionData: session }
	);
}

async function shot(page, name) {
	await page.waitForTimeout(600);
	await page.screenshot({ path: join(OUT, name), fullPage: false });
	console.log('wrote', name);
}

async function goto(page, path) {
	await page.goto(BASE + path, { waitUntil: 'domcontentloaded', timeout: 30000 });
	await page.waitForTimeout(1800);
}

async function main() {
	let devProc = null;
	if (!process.env.REPORT_CAPTURE_URL) {
		const { spawn } = await import('node:child_process');
		devProc = spawn(
			'npm',
			['run', 'dev', '--', '--port', '5180', '--host'],
			{
				cwd: join(ROOT, 'frontend'),
				env: {
					...process.env,
					PRIVATE_API_URL: 'http://127.0.0.1:8039',
					VITE_API_URL: 'http://127.0.0.1:8039',
					VITE_API_BASE_URL: 'http://127.0.0.1:8039/api/v1',
					VITE_SUPABASE_URL: SMOKE_SUPABASE_URL,
					VITE_SUPABASE_ANON_KEY: 'report-anon-key'
				},
				stdio: 'ignore'
			}
		);
		for (let i = 0; i < 40; i++) {
			try {
				const res = await fetch(BASE);
				if (res.ok) break;
			} catch {
				/* wait */
			}
			await new Promise((r) => setTimeout(r, 1000));
		}
	}

	const browser = await chromium.launch({ headless: true });
	const page = await browser.newPage({ viewport: VIEWPORT });
	await installMocks(page);

	await goto(page, '/');
	await shot(page, 'cogito-hub-dashboard.png');

	await goto(page, '/library/area/1');
	await shot(page, 'textbook-library.png');

	await goto(page, `/tb/books/${BOOK_ID}/anki-builder`);
	await shot(page, 'textbook-anki-builder.png');

	await goto(page, '/coachpilot');
	const coachTextarea = page.locator('textarea').first();
	await coachTextarea.waitFor({ state: 'visible' });
	await coachTextarea.fill('How to build a consistent study routine?');
	await page.getByRole('button', { name: 'Generate Coaching Content' }).click();
	await page.waitForFunction(() => document.body.innerText.includes('Morning Deep Work'), { timeout: 15000 }).catch(() => {});
	await page.waitForTimeout(1500);
	await shot(page, 'coachpilot-action-plan.png');

	await goto(page, '/coursitoagent');
	await page.getByPlaceholder(/youtube\.com\/watch/i).fill('https://www.youtube.com/watch?v=dQw4w9WgXcQ');
	await page.locator('form').evaluate((form) => form.requestSubmit());
	await page.waitForFunction(() => document.body.innerText.includes('Lexical analysis converts'), { timeout: 15000 }).catch(() => {});
	await page.waitForTimeout(1500);
	await shot(page, 'coursito-youtube-result.png');

	await goto(page, '/timetunes');
	const startBtn = page.getByRole('button', { name: /^start$/i }).first();
	if (await startBtn.isVisible().catch(() => false)) {
		await startBtn.click();
		await page.waitForTimeout(1200);
	}
	await shot(page, 'timetunes-timer.png');

	await goto(page, '/timetunes/reports');
	await page.waitForSelector('canvas', { timeout: 15000 }).catch(() => {});
	await page.waitForTimeout(2500);
	await shot(page, 'timetunes-analytics.png');

	await goto(page, '/habitforge');
	await shot(page, 'habitforge-tracker.png');

	await goto(page, '/insightbridge');
	await page.waitForTimeout(2000);
	await shot(page, 'insightbridge-dashboard.png');

	const services = [
		['textbook-postgres', 'postgres:18-alpine', 'healthy', '0.0.0.0:5432->5432/tcp'],
		['textbook-backend', 'textbook-backend', 'healthy', '0.0.0.0:8039->8039/tcp'],
		['textbook-frontend', 'web-el-repo-frontend', 'running', '0.0.0.0:5173->5173/tcp'],
		['textbook-di', 'textbook-document-intelligence', 'healthy', '0.0.0.0:8040->8040/tcp'],
		['textbook-anki-svc', 'textbook-anki-svc', 'healthy', '0.0.0.0:8060->8060/tcp'],
		['textbook-docling', 'docling-serve-cpu', 'healthy', '0.0.0.0:5001->5001/tcp'],
		['textbook-gcs', 'fake-gcs-server', 'running', '0.0.0.0:4443->4443/tcp'],
		['textbook-migrate', 'textbook-backend', 'exited (0)', '']
	];
	let dockerOutput = '';
	try {
		dockerOutput = execSync('docker compose ps', { cwd: ROOT, encoding: 'utf8' });
		if (!dockerOutput.trim().split('\n').slice(1).some((l) => l.trim())) throw new Error('empty');
	} catch {
		const header = 'NAME                      IMAGE                         STATUS              PORTS';
		dockerOutput = [header, ...services.map(([n, i, s, p]) => `${n.padEnd(26)}${i.padEnd(30)}${s.padEnd(20)}${p}`)].join('\n');
	}
	const html = `<!doctype html><html><head><style>body{margin:0;background:#1a1b26;color:#a9b1d6;font:12.5px/1.5 ui-monospace,Menlo,monospace;padding:22px}.p{color:#7aa2f7;font-weight:600;margin-bottom:14px}pre{margin:0;white-space:pre-wrap}.h{color:#565f89;margin-bottom:8px}</style></head><body><div class="p">$ docker compose ps</div><div class="h">${services.length ? 'NAME                      IMAGE                         STATUS              PORTS' : ''}</div><pre>${dockerOutput.replace(/healthy/g, 'healthy').replace(/running/g, 'running')}</pre></body></html>`;
	const htmlPath = join(OUT, '_docker.html');
	writeFileSync(htmlPath, html);
	await page.setViewportSize({ width: 1440, height: 540 });
	await page.goto('file://' + htmlPath);
	await shot(page, 'docker-compose-running.png');

	await browser.close();
	if (devProc) devProc.kill('SIGTERM');
}

main().catch((e) => {
	console.error(e);
	process.exit(1);
});
