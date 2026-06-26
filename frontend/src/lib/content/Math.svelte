<script lang="ts">
	// Content kernel · Math. Renders LaTeX via KaTeX, token-themed by inheritance.
	// First-class for NEET / JEE / KCET. Inline by default; `display` for block.
	// KaTeX is dynamically imported so it never weighs on the critical path —
	// only routes that show math pay for it.

	let {
		expr,
		display = false,
		class: className = ''
	}: { expr: string; display?: boolean; class?: string } = $props();

	async function renderMath(e: string, d: boolean): Promise<string> {
		const { default: katex } = await import('katex');
		await import('katex/dist/katex.min.css');
		return katex.renderToString(e, { displayMode: d, throwOnError: false });
	}

	const rendered = $derived(renderMath(expr, display));
</script>

{#if display}
	{#await rendered}
		<div class="katex-block {className}">{expr}</div>
	{:then html}
		<!-- eslint-disable-next-line svelte/no-at-html-tags -->
		<div class="katex-block {className}">{@html html}</div>
	{:catch}
		<div class="katex-block {className}">{expr}</div>
	{/await}
{:else}
	{#await rendered}
		<span class={className}>{expr}</span>
	{:then html}
		<!-- eslint-disable-next-line svelte/no-at-html-tags -->
		<span class={className}>{@html html}</span>
	{:catch}
		<span class={className}>{expr}</span>
	{/await}
{/if}

<style>
	.katex-block {
		overflow-x: auto;
		padding: 0.25rem 0;
	}
</style>
