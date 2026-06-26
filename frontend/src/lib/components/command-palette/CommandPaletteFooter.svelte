<script lang="ts">
	import { cn } from '$lib/utils.js';

	let { class: className }: { class?: string } = $props();
</script>

<div
	class={cn(
		'border-t bg-muted/30 text-muted-foreground flex items-center gap-4 px-3 py-2 text-[11px]',
		className
	)}
>
	<span class="flex items-center gap-1.5">
		<kbd class="bg-background border rounded px-1 font-mono text-[10px]">↑↓</kbd>
		navigate
	</span>
	<span class="flex items-center gap-1.5">
		<kbd class="bg-background border rounded px-1 font-mono text-[10px]">↵</kbd>
		select
	</span>
	<span class="flex items-center gap-1.5">
		<kbd class="bg-background border rounded px-1 font-mono text-[10px]">esc</kbd>
		close
	</span>
	<span class="ms-auto flex items-center gap-1.5">
		<kbd class="bg-background border rounded px-1 font-mono text-[10px]">⌘K</kbd>
		toggle
	</span>
</div>
