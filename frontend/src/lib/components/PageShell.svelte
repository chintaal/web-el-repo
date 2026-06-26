<script lang="ts">
	import type { Snippet } from "svelte";
	import { page } from "$lib/styles/layout.js";
	import { cn } from "$lib/utils.js";

	let {
		width = "base",
		class: className,
		children
	}: {
		width?: keyof typeof page;
		class?: string;
		children?: Snippet;
	} = $props();
</script>

<div class={cn(page[width], className)}>
	{@render children?.()}
</div>
