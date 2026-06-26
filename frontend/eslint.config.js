import js from '@eslint/js';
import svelte from 'eslint-plugin-svelte';
import globals from 'globals';
import ts from 'typescript-eslint';
import svelteConfig from './svelte.config.js';

export default ts.config(
	js.configs.recommended,
	...ts.configs.recommended,
	...svelte.configs.recommended,
	{
		languageOptions: {
			globals: { ...globals.browser, ...globals.node }
		},
		rules: {
			// Legacy code carries many of these; keep them visible but non-blocking.
			'@typescript-eslint/no-explicit-any': 'warn',
			'@typescript-eslint/no-unused-vars': ['warn', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
			// Newer SvelteKit resolve()-link API is not adopted across this codebase
			// (legacy tb/scrapers use plain goto/href). Off for consistency; revisit
			// if/when the whole app migrates to typed route resolution.
			'svelte/no-navigation-without-resolve': 'off',
			// Best-practice nits on static, non-reordering lists — visible, non-blocking.
			'svelte/require-each-key': 'warn',
			'svelte/no-useless-mustaches': 'warn'
		}
	},
	{
		files: ['**/*.svelte', '**/*.svelte.ts', '**/*.svelte.js'],
		languageOptions: {
			parserOptions: { extraFileExtensions: ['.svelte'], parser: ts.parser, svelteConfig }
		}
	},
	// ── Platform law: features must not import each other (firewall) ───────────
	{
		files: ['src/lib/tb/**'],
		rules: {
			'no-restricted-imports': [
				'error',
				{ patterns: [{ group: ['$lib/scrapers', '$lib/scrapers/*'], message: 'Cross-feature import: tb must not depend on scrapers. Communicate via entities/events/manifest.' }] }
			]
		}
	},
	{
		files: ['src/lib/scrapers/**'],
		rules: {
			'no-restricted-imports': [
				'error',
				{ patterns: [{ group: ['$lib/tb', '$lib/tb/*'], message: 'Cross-feature import: scrapers must not depend on tb. Communicate via entities/events/manifest.' }] }
			]
		}
	},
	{
		ignores: [
			'build/',
			'.svelte-kit/',
			'dist/',
			'playwright-report/',
			'e2e/',
			'**/*.generated.ts'
		]
	}
);
