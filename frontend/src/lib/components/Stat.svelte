<script lang="ts">
	import { cardBase, text } from "$lib/styles/tokens.js";
	import { cn } from "$lib/utils.js";

	let {
		label,
		value,
		delta = "",
		muted = false,
		class: className
	}: {
		label: string;
		value: string | number;
		delta?: string;
		muted?: boolean;
		class?: string;
	} = $props();
</script>

<div class={cn(cardBase, "p-4 space-y-1", className)}>
	<p class={text.caption}>{label}</p>
	<p class={cn("text-2xl font-semibold tracking-tight tabular-nums", muted && "text-muted-foreground")}>{value}</p>
	{#if delta}<p class={cn(text.caption, "text-success")}>{delta}</p>{/if}
</div>
