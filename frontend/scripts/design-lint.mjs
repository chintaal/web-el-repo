// Design-token linter — enforces "tokens are law, no magic colors" (Law #9).
// Flags arbitrary hex-in-class (bg-[#fff]) and raw Tailwind palette colors
// (text-red-500) that bypass the semantic tokens. Holds the platform SUBSTRATE
// to the standard; reports legacy tb/scrapers hits as out-of-scope (informational).
import { readdirSync, statSync, readFileSync } from 'node:fs';
import { join, relative, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const projectRoot = join(here, '..');
const srcDir = join(projectRoot, 'src');

// Paths held to the token-only standard (the substrate built in M0–M6).
const SUBSTRATE = [
	'lib/surfaces', 'lib/command', 'lib/layout', 'lib/features', 'lib/data',
	'lib/events', 'lib/entities', 'lib/coach', 'lib/content',
	'lib/stores/inspector', 'lib/stores/workspace', 'lib/stores/aiSession', 'lib/stores/session',
	'routes/dev', 'routes/+layout', 'routes/(app)/+layout', 'routes/(focus)',
	'routes/(app)/home', 'routes/(app)/learn', 'routes/(app)/read', 'routes/(app)/ask', 'routes/(app)/library'
];

function walk(dir, out = []) {
	for (const n of readdirSync(dir)) {
		if (n === 'node_modules' || n === '.svelte-kit' || n === 'build') continue;
		const p = join(dir, n);
		if (statSync(p).isDirectory()) walk(p, out);
		else if (/\.(svelte|css|ts)$/.test(n)) out.push(p);
	}
	return out;
}

const HEX_IN_CLASS = /\[#[0-9a-fA-F]{3,8}\]/g;
const TW_PALETTE =
	/\b(?:bg|text|border|ring|fill|stroke|from|to|via|decoration|outline|divide)-(?:red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|slate|gray|zinc|neutral|stone)-\d{2,3}\b/g;

let substrateViolations = 0;
let legacyViolations = 0;
const lines = [];

for (const f of walk(srcDir)) {
	if (f.endsWith('layout.css')) continue; // tokens are defined here
	const rel = relative(projectRoot, f).replace(/\\/g, '/');
	const text = readFileSync(f, 'utf8');
	const hits = [];
	for (const re of [HEX_IN_CLASS, TW_PALETTE]) {
		re.lastIndex = 0;
		let m;
		while ((m = re.exec(text))) hits.push(m[0]);
	}
	if (!hits.length) continue;
	const isSubstrate = SUBSTRATE.some((s) => rel.includes('src/' + s));
	if (isSubstrate) substrateViolations += hits.length;
	else legacyViolations += hits.length;
	lines.push(`${isSubstrate ? '❌ SUBSTRATE' : '·  legacy   '} ${rel}: ${[...new Set(hits)].join(', ')}`);
}

console.log(lines.join('\n') || 'No color-token violations found.');
console.log(`\n[design-lint] substrate violations: ${substrateViolations} · legacy (out-of-scope): ${legacyViolations}`);
process.exit(substrateViolations > 0 ? 1 : 0);
