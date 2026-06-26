import adapter from '@sveltejs/adapter-node';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
const config = {
	// Consult https://svelte.dev/docs/kit/integrations
	// for more information about preprocessors
	preprocess: vitePreprocess(),

	kit: {
		// adapter-node builds a Node.js server suitable for Cloud Run / Docker.
		// Switch back to adapter-auto for local dev if desired.
		adapter: adapter({ out: 'build' })
	}
};

export default config;
