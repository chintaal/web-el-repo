import tailwindcss from '@tailwindcss/vite';
import { sveltekit } from '@sveltejs/kit/vite';
import { visualizer } from 'rollup-plugin-visualizer';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [
		tailwindcss(),
		sveltekit(),
		process.env.ANALYZE === 'true' &&
			visualizer({
				filename: 'build/stats.html',
				gzipSize: true,
				brotliSize: true,
				open: false
			})
	].filter(Boolean),
	server: {
		port: parseInt(process.env.PORT ?? '5173'),
		strictPort: false
	},
	build: {
		rollupOptions: {
			output: {
				manualChunks(id) {
					if (id.includes('node_modules/bits-ui')) {
						return 'vendor-bits-ui';
					}
					if (id.includes('node_modules/@supabase/supabase-js')) {
						return 'vendor-supabase';
					}
				}
			}
		}
	}
});
