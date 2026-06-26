<script lang="ts">
	import { cn, type WithElementRef } from "$lib/utils.js";
	import type { HTMLAttributes } from "svelte/elements";

	let {
		ref = $bindable(null),
		class: className,
		children,
		...restProps
	}: WithElementRef<HTMLAttributes<HTMLDivElement>> = $props();
</script>

<div
	bind:this={ref}
	data-slot="empty"
	class={cn(
		"flex min-w-0 flex-1 flex-col items-center justify-center gap-6 rounded-xl border border-dashed border-border/50 bg-muted/20 p-6 text-center text-balance duration-[var(--duration-base)] md:p-12",
		className
	)}
	{...restProps}
>
	{@render children?.()}
</div>
