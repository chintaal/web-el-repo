<script lang="ts">
	/**
	 * InspectorShell — reusable contextual side-panel chrome.
	 *
	 * Docked (default): inline in the app shell flex row; no backdrop.
	 * Overlay: fixed to the viewport with optional backdrop dismiss.
	 *
	 * @example docked in (app) layout
	 * ```svelte
	 * <InspectorShell title={entity.title} onClose={() => inspector.close()} bind:width={inspector.width}>
	 *   <HabitDetailInspector {entity} />
	 * </InspectorShell>
	 * ```
	 */
	import type { Snippet } from 'svelte';
	import X from '@lucide/svelte/icons/x';
	import { cn } from '$lib/utils.js';

	let {
		open = true,
		title = 'Inspector',
		subtitle,
		onClose,
		resizable = true,
		backdrop = false,
		docked = true,
		width = $bindable(320),
		ariaLabel = 'Inspector',
		class: className,
		header,
		children,
		footer,
	}: {
		open?: boolean;
		title?: string;
		subtitle?: string;
		onClose?: () => void;
		resizable?: boolean;
		backdrop?: boolean;
		docked?: boolean;
		width?: number;
		ariaLabel?: string;
		class?: string;
		header?: Snippet;
		footer?: Snippet;
		children?: Snippet;
	} = $props();

	const MIN_WIDTH = 280;
	const MAX_WIDTH = 480;

	function clampWidth(next: number) {
		return Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, next));
	}

	function startResize(event: PointerEvent) {
		event.preventDefault();
		const startX = event.clientX;
		const startWidth = width;

		function onMove(ev: PointerEvent) {
			width = clampWidth(startWidth - (ev.clientX - startX));
		}

		function onUp() {
			window.removeEventListener('pointermove', onMove);
			window.removeEventListener('pointerup', onUp);
		}

		window.addEventListener('pointermove', onMove);
		window.addEventListener('pointerup', onUp);
	}
</script>

{#if open}
	{#if backdrop}
		<button
			type="button"
			class="fixed inset-0 z-40 bg-black/40 animate-fade"
			onclick={onClose}
			aria-label="Close inspector"
		></button>
	{/if}

	<aside
		class={cn(
			'group/inspector flex shrink-0 flex-col border-border bg-card animate-right',
			docked
				? 'relative h-full border-l'
				: 'fixed inset-y-0 right-0 z-50 border-l shadow-2xl',
			className
		)}
		style:width="{width}px"
		style:max-width="min(92vw, var(--inspector-max))"
		aria-label={ariaLabel}
	>
		{#if resizable}
			<div
				class={cn(
					'absolute inset-y-0 left-0 z-10 w-1 -translate-x-1/2 cursor-col-resize',
					'bg-transparent transition-colors hover:bg-primary/40',
					'group-hover/inspector:bg-border/60'
				)}
				onpointerdown={startResize}
				role="separator"
				aria-orientation="vertical"
				aria-label="Resize inspector"
			></div>
		{/if}

		<header
			class="flex h-[var(--header-height)] shrink-0 items-center justify-between gap-3 border-b border-border px-3"
		>
			{#if header}
				{@render header()}
			{:else}
				<div class="min-w-0 flex-1">
					<div class="truncate text-xs font-medium text-muted-foreground">{title}</div>
					{#if subtitle}
						<div class="truncate text-[10px] text-muted-foreground/80">{subtitle}</div>
					{/if}
				</div>
			{/if}

			{#if onClose}
				<button
					type="button"
					class="inline-flex size-6 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
					onclick={onClose}
					aria-label="Close inspector"
				>
					<X class="size-4" />
				</button>
			{/if}
		</header>

		<div class="min-h-0 flex-1 overflow-y-auto p-4">
			{@render children?.()}
		</div>

		{#if footer}
			<footer class="shrink-0 border-t border-border p-3">
				{@render footer()}
			</footer>
		{/if}
	</aside>
{/if}
