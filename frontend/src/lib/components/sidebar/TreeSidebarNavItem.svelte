<script lang="ts">
	import { goto } from '$app/navigation';
	import type { Component } from 'svelte';
	import * as Sidebar from '$lib/components/ui/sidebar/index.js';
	import { sidebarLiveState } from '$lib/stores/sidebarLiveState';
	import { cn } from '$lib/utils.js';

	let {
		href,
		label,
		icon: Icon,
		isActive = false,
		liveStateKey,
		class: className = ''
	}: {
		href: string;
		label: string;
		icon: Component;
		isActive?: boolean;
		liveStateKey?: string;
		class?: string;
	} = $props();

	let liveIndicator = $derived.by(() => {
		if (!liveStateKey) return undefined;
		return $sidebarLiveState[liveStateKey];
	});
</script>

<Sidebar.MenuItem class="relative">
	{#if isActive}
		<span
			class="pointer-events-none absolute inset-y-1 left-0 z-10 w-0.5 rounded-full bg-sidebar-primary shadow-[0_0_8px_color-mix(in_oklch,var(--sidebar-primary)_60%,transparent)] transition-opacity duration-200"
			aria-hidden="true"
		></span>
	{/if}
	<Sidebar.MenuButton
		{isActive}
		tooltipContent={label}
		onclick={() => goto(href)}
		class={cn(
			'relative rounded-lg h-8 gap-2.5 px-2.5 text-[13px] font-medium',
			'text-sidebar-foreground/75 hover:text-sidebar-foreground',
			'hover:bg-sidebar-accent/80 hover:shadow-[inset_0_1px_0_0_color-mix(in_oklch,var(--sidebar-foreground)_6%,transparent)]',
			'transition-all duration-200 ease-out',
			'data-[active=true]:bg-sidebar-accent data-[active=true]:text-sidebar-foreground data-[active=true]:font-semibold',
			'data-[active=true]:shadow-[inset_0_1px_0_0_color-mix(in_oklch,var(--sidebar-foreground)_8%,transparent)]',
			className
		)}
	>
		<Icon class={cn('h-4 w-4 shrink-0', isActive ? 'opacity-100' : 'opacity-70')} />
		<span class="flex-1 truncate">{label}</span>
		{#if liveIndicator}
			{#if liveIndicator.kind === 'pulse'}
				<span
					class="relative ml-auto flex h-2 w-2 shrink-0"
					title={liveIndicator.label}
					aria-label={liveIndicator.label}
				>
					<span
						class="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400/70"
					></span>
					<span
						class="relative inline-flex h-2 w-2 rounded-full bg-emerald-500 ring-2 ring-sidebar/60"
					></span>
				</span>
			{:else if liveIndicator.kind === 'badge' && liveIndicator.badge}
				<Sidebar.MenuBadge
					class="static ml-auto bg-sidebar-primary/15 text-sidebar-primary text-[10px] px-1.5 h-4 min-w-4 font-semibold"
				>
					{liveIndicator.badge}
				</Sidebar.MenuBadge>
			{/if}
		{/if}
	</Sidebar.MenuButton>
</Sidebar.MenuItem>
