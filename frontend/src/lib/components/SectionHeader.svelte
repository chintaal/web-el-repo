<script lang="ts">
	import type { Snippet } from "svelte";
	import { text } from "$lib/styles/tokens.js";
	import { cn } from "$lib/utils.js";

	let {
		title,
		subtitle = "",
		class: className,
		action
	}: {
		title: string;
		subtitle?: string;
		class?: string;
		action?: Snippet;
	} = $props();
</script>

<div class={cn("flex items-start justify-between gap-4", className)}>
	<div class="min-w-0">
		<h2 class={text.heading}>{title}</h2>
		{#if subtitle}<p class={cn(text.caption, "mt-0.5")}>{subtitle}</p>{/if}
	</div>
	{#if action}<div class="shrink-0">{@render action()}</div>{/if}
</div>
