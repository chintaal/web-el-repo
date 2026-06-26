<script lang="ts">
	// Content kernel · Code. Syntax highlighting via Shiki (dual light/dark theme).
	// First-class for DSA / coding practice. Shiki is dynamically imported so it
	// never weighs on the critical path — only routes that show code pay for it.
	import type { BundledLanguage } from 'shiki';

	let {
		code,
		lang = 'text',
		class: className = ''
	}: { code: string; lang?: string; class?: string } = $props();

	async function highlight(c: string, l: string): Promise<string> {
		const { codeToHtml } = await import('shiki');
		return codeToHtml(c, {
			lang: l as BundledLanguage,
			themes: { light: 'github-light', dark: 'github-dark' }
		});
	}

	const rendered = $derived(highlight(code, lang));
</script>

<div class={className}>
	{#await rendered}
		<pre class="shiki"><code>{code}</code></pre>
	{:then html}
		<!-- eslint-disable-next-line svelte/no-at-html-tags -->
		{@html html}
	{:catch}
		<pre class="shiki"><code>{code}</code></pre>
	{/await}
</div>
