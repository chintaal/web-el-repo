<script lang="ts">
	import * as Sidebar from '$lib/components/ui/sidebar/index.js';
	import { cn } from '$lib/utils.js';
	import type { Snippet } from 'svelte';

	let {
		title,
		class: className = '',
		contentClass = '',
		children,
		action
	}: {
		title: string;
		class?: string;
		contentClass?: string;
		children: Snippet;
		action?: Snippet;
	} = $props();
</script>

<Sidebar.Group class={cn('pb-2', className)}>
	<Sidebar.GroupLabel
		class="mb-1 flex items-center justify-between px-2 text-[11px] font-semibold uppercase tracking-widest text-sidebar-foreground/40"
	>
		<span>{title}</span>
		{#if action}
			{@render action()}
		{/if}
	</Sidebar.GroupLabel>
	<Sidebar.GroupContent class={contentClass}>
		{@render children()}
	</Sidebar.GroupContent>
</Sidebar.Group>
