<script lang="ts">
	import type { Snippet } from "svelte";
	import { text } from "$lib/styles/tokens.js";
	import { cn } from "$lib/utils.js";

	let {
		title,
		subtitle = "",
		class: className,
		icon,
		action
	}: {
		title: string;
		subtitle?: string;
		class?: string;
		icon?: Snippet;
		action?: Snippet;
	} = $props();
</script>

<div class={cn("flex flex-col items-center justify-center gap-4 py-16 text-center", className)}>
	{#if icon}
		{@render icon()}
	{:else}
		<div class="flex gap-1.5">
			<span class="size-2 rounded-full bg-muted-foreground/20"></span>
			<span class="size-2 rounded-full bg-muted-foreground/30"></span>
			<span class="size-2 rounded-full bg-muted-foreground/20"></span>
		</div>
	{/if}
	<div class="space-y-1">
		<p class={text.subheading}>{title}</p>
		{#if subtitle}<p class={cn(text.caption, "max-w-xs")}>{subtitle}</p>{/if}
	</div>
	{#if action}{@render action()}{/if}
</div>
