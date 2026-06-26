<script lang="ts">
	// Content kernel · Math. Renders LaTeX via KaTeX, token-themed by inheritance.
	// First-class for NEET / JEE / KCET. Inline by default; `display` for block.
	import katex from 'katex';
	import 'katex/dist/katex.min.css';

	let {
		expr,
		display = false,
		class: className = ''
	}: { expr: string; display?: boolean; class?: string } = $props();

	const html = $derived(katex.renderToString(expr, { displayMode: display, throwOnError: false }));
</script>

{#if display}
	<!-- eslint-disable-next-line svelte/no-at-html-tags -->
	<div class="katex-block {className}">{@html html}</div>
{:else}
	<!-- eslint-disable-next-line svelte/no-at-html-tags -->
	<span class={className}>{@html html}</span>
{/if}

<style>
	.katex-block {
		overflow-x: auto;
		padding: 0.25rem 0;
	}
</style>
