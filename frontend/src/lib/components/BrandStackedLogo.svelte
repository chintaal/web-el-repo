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
	}

	let {
		size = 'md',
		interactive = true,
		href = '/',
		className = '',
		label = 'Textbook Tools'
	}: Props = $props();

	const sizeClasses: Record<Size, string> = {
		sm: 'h-16 rounded-2xl px-2.5 py-2',
		md: 'h-20 rounded-[1.1rem] px-3 py-2.5',
		lg: 'h-24 rounded-[1.2rem] px-3.5 py-3'
	};

	const imageClasses: Record<Size, string> = {
		sm: 'h-10',
		md: 'h-12',
		lg: 'h-14'
	};

	let wrapperClass = $derived(
		cn(
			'inline-flex items-center justify-center border border-black/[0.06] bg-gradient-to-b from-white via-slate-50 to-white shadow-[0_10px_28px_-18px_rgba(15,23,42,0.7)] dark:border-white/10 dark:from-slate-900 dark:via-slate-800/95 dark:to-slate-900 dark:shadow-[0_12px_30px_-18px_rgba(0,0,0,0.85)]',
			sizeClasses[size],
			interactive &&
				href !== null &&
				'cursor-pointer transition-all duration-200 ease-out hover:-translate-y-1 hover:scale-[1.025] hover:shadow-[0_18px_36px_-20px_rgba(99,102,241,0.7)] dark:hover:shadow-[0_20px_38px_-20px_rgba(56,189,248,0.6)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-500/70 focus-visible:ring-offset-2 focus-visible:ring-offset-background',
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
			src="/logos/lm/app-logo-lm.svg"
			alt={label}
			class={cn('w-auto dark:hidden', imageClasses[size])}
		/>
		<img
			src="/logos/dm/app-logo-dm.svg"
			alt={label}
			class={cn('hidden w-auto dark:block', imageClasses[size])}
		/>
	</button>
{:else}
	<div class={wrapperClass} aria-label={label} title={label}>
		<img
			src="/logos/lm/app-logo-lm.svg"
			alt={label}
			class={cn('w-auto dark:hidden', imageClasses[size])}
		/>
		<img
			src="/logos/dm/app-logo-dm.svg"
			alt={label}
			class={cn('hidden w-auto dark:block', imageClasses[size])}
		/>
	</div>
{/if}
