<script lang="ts">
	// Root layout — global concerns only (no shell, no guard). Every group
	// — (app), (auth), (focus), and /dev — inherits this. The three-zone
	// shell lives in (app)/+layout.svelte.
	import './layout.css';
	import { onMount } from 'svelte';
	import { ModeWatcher } from 'mode-watcher';
	import { Toaster } from '$lib/components/ui/sonner/index.js';
	import { initFeatures } from '$lib/features';
	import { initWebVitals } from '$lib/perf/web-vitals';

	let { children } = $props();

	// Register all build-time feature manifests (nav, commands, entity types).
	initFeatures();

	onMount(() => {
		initWebVitals();
	});
</script>

<svelte:head><title>Textbook Tools</title></svelte:head>

<ModeWatcher />
{@render children()}
<Toaster richColors closeButton />
