<script lang="ts">
	import type { HTMLAttributes } from "svelte/elements";
	import { cn, type WithElementRef } from "$lib/utils.js";
	import { cardHoverable } from "$lib/styles/tokens.js";

	let {
		ref = $bindable(null),
		class: className,
		children,
		...restProps
	}: WithElementRef<HTMLAttributes<HTMLDivElement>> = $props();
</script>

<div
	bind:this={ref}
	data-slot="card"
	class={cn(
		cardHoverable,
		"flex flex-col gap-6 py-6 border-border/80 transition-[box-shadow,transform,border-color] duration-[var(--duration-base)] ease-[var(--ease-out)]",
		className
	)}
	{...restProps}
>
	{@render children?.()}
</div>
