<script lang="ts">
	import { goto } from '$app/navigation';
	import { cn } from '$lib/utils.js';

	type Size = 'sm' | 'md' | 'lg';
	type Source = 'logo' | 'favicon';

	interface Props {
		size?: Size;
		source?: Source;
		interactive?: boolean;
		href?: string | null;
		className?: string;
		label?: string;
	}

	let {
		size = 'md',
		source = 'logo',
		interactive = true,
		href = '/',
		className = '',
		label = 'Textbook Tools'
	}: Props = $props();

	const sizeClasses: Record<Size, string> = {
		sm: 'size-9 rounded-xl p-1.5',
		md: 'size-11 rounded-2xl p-2',
		lg: 'size-14 rounded-2xl p-2.5'
	};

	let wrapperClass = $derived(
		cn(
			'inline-flex items-center justify-center border border-black/[0.06] bg-gradient-to-b from-white to-slate-50/95 shadow-[0_8px_20px_-14px_rgba(15,23,42,0.65)] dark:border-white/10 dark:from-slate-900 dark:to-slate-800/90 dark:shadow-[0_10px_24px_-14px_rgba(0,0,0,0.8)]',
			sizeClasses[size],
			interactive &&
				href !== null &&
				'cursor-pointer transition-all duration-200 ease-out hover:-translate-y-0.5 hover:scale-[1.03] hover:shadow-[0_16px_30px_-18px_rgba(99,102,241,0.7)] dark:hover:shadow-[0_18px_34px_-18px_rgba(56,189,248,0.6)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-500/70 focus-visible:ring-offset-2 focus-visible:ring-offset-background',
			className
		)
	);

	let src = $derived(source === 'favicon' ? '/favicon.svg' : '/logos/app-logo.svg');

	function handleActivate() {
		if (href !== null) void goto(href);
	}
</script>

{#if href !== null}
	<button type="button" class={wrapperClass} onclick={handleActivate} aria-label={label} title={label}>
		<img src={src} alt={label} class="h-full w-full object-contain" />
	</button>
{:else}
	<div class={wrapperClass} aria-label={label} title={label}>
		<img src={src} alt={label} class="h-full w-full object-contain" />
	</div>
{/if}
