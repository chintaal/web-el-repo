<script lang="ts">
	import type { Snippet } from 'svelte';
	import { cn } from '$lib/utils.js';

	interface Props {
		title: string;
		description?: string;
		class?: string;
		/** Extra content below the title row (stats, tabs, breadcrumbs). */
		bottom?: Snippet;
		actions?: Snippet;
	}

	let { title, description, class: className, bottom, actions }: Props = $props();
</script>

<header class={cn('mb-8', className)}>
	<div class="flex items-start justify-between gap-4">
		<div class="min-w-0">
			<h1
				class="font-display text-[1.875rem] font-bold leading-tight tracking-tight text-foreground"
			>
				{title}
			</h1>
			{#if description}
				<p class="mt-1 text-sm text-muted-foreground">{description}</p>
			{/if}
		</div>
		{#if actions}
			<div class="flex shrink-0 items-center gap-2">
				{@render actions()}
			</div>
		{/if}
	</div>
	{#if bottom}
		<div class="mt-5">
			{@render bottom()}
		</div>
	{/if}
</header>
