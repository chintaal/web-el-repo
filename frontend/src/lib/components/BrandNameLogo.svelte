<script lang="ts">
	import { goto } from '$app/navigation';
	import { cn } from '$lib/utils.js';

	type Size = 'sm' | 'md' | 'lg';

	interface Props {
		size?: Size;
		interactive?: boolean;
		href?: string | null;
		className?: string;
		label?: string;
		bare?: boolean;
	}

	let {
		size = 'md',
		interactive = true,
		href = '/',
		className = '',
		label = 'Textbook Tools',
		bare = false
	}: Props = $props();

	const sizeClasses: Record<Size, string> = {
		sm: 'h-7 rounded-xl px-2',
		md: 'h-9 rounded-2xl px-2.5',
		lg: 'h-11 rounded-2xl px-3'
	};

	const imageClasses: Record<Size, string> = {
		sm: 'h-3.5',
		md: 'h-4',
		lg: 'h-5'
	};

	let wrapperClass = $derived(
		cn(
			bare
				? 'inline-flex items-center justify-center'
				: 'inline-flex items-center justify-center border border-black/[0.06] bg-gradient-to-b from-white to-slate-50/95 shadow-[0_6px_18px_-12px_rgba(15,23,42,0.65)] dark:border-white/10 dark:from-slate-900 dark:to-slate-800/85 dark:shadow-[0_8px_20px_-12px_rgba(0,0,0,0.75)]',
			bare ? '' : sizeClasses[size],
			interactive &&
				href !== null &&
				'cursor-pointer transition-all duration-200 ease-out hover:-translate-y-0.5 hover:scale-[1.02] hover:shadow-[0_14px_28px_-16px_rgba(99,102,241,0.65)] dark:hover:shadow-[0_16px_30px_-16px_rgba(56,189,248,0.55)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-500/70 focus-visible:ring-offset-2 focus-visible:ring-offset-background',
			className
		)
	);

	function handleActivate() {
		if (href !== null) void goto(href);
	}
</script>

{#if href !== null}
	<button type="button" class={wrapperClass} onclick={handleActivate} aria-label={label} title={label}>
		<img
			src="/logos/lm/app-namelogo-lm.svg"
			alt={label}
			class={cn('w-auto dark:hidden', imageClasses[size])}
		/>
		<img
			src="/logos/dm/app-namelogo-dm.svg"
			alt={label}
			class={cn('hidden w-auto dark:block', imageClasses[size])}
		/>
	</button>
{:else}
	<div class={wrapperClass} aria-label={label} title={label}>
		<img
			src="/logos/lm/app-namelogo-lm.svg"
			alt={label}
			class={cn('w-auto dark:hidden', imageClasses[size])}
		/>
		<img
			src="/logos/dm/app-namelogo-dm.svg"
			alt={label}
			class={cn('hidden w-auto dark:block', imageClasses[size])}
		/>
	</div>
{/if}
