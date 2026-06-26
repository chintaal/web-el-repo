<script lang="ts">
	import { fuzzyHighlight } from '$lib/command/fuzzy';

	let { text, query }: { text: string; query: string } = $props();

	const segments = $derived(fuzzyHighlight(text, query));
</script>

<span>
	{#each segments as seg, i (i)}
		{#if seg.match}
			<span class="rounded-sm bg-primary/15 font-medium text-primary">{seg.text}</span>
		{:else}
			{seg.text}
		{/if}
	{/each}
</span>
