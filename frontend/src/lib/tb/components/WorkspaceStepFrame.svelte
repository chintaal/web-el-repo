<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		title: string;
		description?: string;
		children: Snippet;
	}

	let { title, description, children }: Props = $props();
</script>

<div class="border-b bg-muted/20 px-6 py-4">
	<div class="mx-auto max-w-5xl">
		<h2 class="text-lg font-semibold tracking-tight">{title}</h2>
		{#if description}
			<p class="mt-0.5 text-sm text-muted-foreground">{description}</p>
		{/if}
	</div>
</div>

<div class="mx-auto max-w-5xl">
	{@render children()}
</div>
