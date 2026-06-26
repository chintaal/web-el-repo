<script lang="ts">
	import type { Snippet } from 'svelte';
	import { cn } from '$lib/utils.js';

	type Variant = 'light' | 'dark' | 'brand-blue' | 'brand-pink';

	interface Props {
		variant?: Variant;
		accent?: string;
		class?: string;
		children: Snippet;
	}

	let { variant = 'light', accent, class: className, children }: Props = $props();

	const variants: Record<Variant, string> = {
		light: 'bg-gradient-to-b from-background to-muted/30 text-foreground',
		dark: 'bg-gradient-to-b from-gray-900 to-gray-800 text-white',
		'brand-blue': 'bg-gradient-to-b from-blue-50 to-white text-gray-900',
		'brand-pink': 'bg-gradient-to-b from-white to-gray-50 text-gray-900'
	};
</script>

<!--
  Marketing / info landing pages. Lives inside the (app) scroll surface — uses
  min-h-full rather than min-h-screen so it doesn't fight the platform shell.
-->
<article data-accent={accent} class={cn('min-h-full overflow-x-hidden', variants[variant], className)}>
	{@render children()}
</article>
