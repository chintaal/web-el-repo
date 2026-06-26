<script lang="ts">
	import type { Snippet } from 'svelte';
	import { cn } from '$lib/utils.js';
	import { page as pageLayout } from '$lib/styles/layout';
	import PageHeader from './PageHeader.svelte';

	type PageWidth = 'base' | 'narrow' | 'wide' | 'full';

	interface Props {
		title?: string;
		description?: string;
		/** Sets `data-accent` for per-app theming (e.g. amber, violet, rose). */
		accent?: string;
		width?: PageWidth;
		class?: string;
		headerClass?: string;
		animate?: boolean;
		/** Replace the default PageHeader entirely. */
		header?: Snippet;
		/** Header actions slot (right side of title row). */
		actions?: Snippet;
		/** Content below the title row inside PageHeader. */
		headerBottom?: Snippet;
		/** Optional page-local inspector / side panel (lg+). */
		inspector?: Snippet;
		children: Snippet;
	}

	let {
		title,
		description,
		accent,
		width = 'base',
		class: className,
		headerClass,
		animate = false,
		header,
		actions,
		headerBottom,
		inspector,
		children
	}: Props = $props();

	const containerClass: Record<PageWidth, string> = {
		base: pageLayout.base,
		narrow: pageLayout.narrow,
		wide: pageLayout.wide,
		full: pageLayout.full
	};
</script>

<div
	data-accent={accent}
	class={cn(containerClass[width], 'pb-20', animate && 'animate-in', className)}
>
	{#if header}
		{@render header()}
	{:else if title}
		<PageHeader {title} {description} class={headerClass} {actions} bottom={headerBottom} />
	{/if}

	{#if inspector}
		<div class="flex min-w-0 gap-6">
			<div class="min-w-0 flex-1">
				{@render children()}
			</div>
			<aside
				class="hidden w-72 shrink-0 lg:block"
				aria-label="Page inspector"
			>
				{@render inspector()}
			</aside>
		</div>
	{:else}
		{@render children()}
	{/if}
</div>
