<script lang="ts">
	// The right-hand Inspector zone of the app shell. Collapsed (renders nothing)
	// until an entity is focused, so it never costs width unless in use.
	import { inspector } from '$lib/stores/inspector.svelte';
	import { aiSession } from '$lib/stores/aiSession.svelte';
	import { toast } from '$lib/stores/toast';
	import X from '@lucide/svelte/icons/x';
	import Sparkles from '@lucide/svelte/icons/sparkles';

	function askAI() {
		const e = inspector.entity;
		if (!e) return;
		aiSession.ask(`Tell me about ${e.title}`, e);
		toast.info(`Asked AI about ${e.title}`);
	}
</script>

{#if inspector.open}
	<aside
		class="flex w-80 shrink-0 flex-col border-l border-border bg-card animate-left"
		aria-label="Inspector"
	>
		<header
			class="flex h-[var(--header-height)] shrink-0 items-center justify-between border-b border-border px-3"
		>
			<span class="text-xs font-medium text-muted-foreground">Inspector</span>
			<button
				class="inline-flex size-6 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
				onclick={() => inspector.close()}
				aria-label="Close inspector"
			>
				<X class="size-4" />
			</button>
		</header>

		<div class="flex-1 overflow-y-auto p-4">
			{#if inspector.entity}
				<div class="space-y-1">
					<div class="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
						{inspector.entity.type}
					</div>
					<h3 class="text-sm font-semibold leading-snug">{inspector.entity.title}</h3>
					{#if inspector.entity.subtitle}
						<p class="text-xs text-muted-foreground">{inspector.entity.subtitle}</p>
					{/if}
				</div>

				<button
					class="mt-4 inline-flex h-[var(--control-h)] w-full items-center justify-center gap-1.5 rounded-[var(--radius)] bg-primary px-[var(--control-px)] text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90"
					onclick={askAI}
				>
					<Sparkles class="size-4" /> Ask AI about this
				</button>
			{:else}
				<p class="text-xs text-muted-foreground">Select something to inspect.</p>
			{/if}
		</div>
	</aside>
{/if}
