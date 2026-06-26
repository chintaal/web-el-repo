<script lang="ts">
	import { cn } from '$lib/utils.js';
	import Wrench from '@lucide/svelte/icons/wrench';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertCircle from '@lucide/svelte/icons/alert-circle';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import type { ToolCall } from './ChatMessage.svelte';

	interface Props {
		tool: ToolCall;
	}

	let { tool }: Props = $props();
	let expanded = $state(false);
</script>

<div class="w-full overflow-hidden rounded-xl border border-border/70 bg-muted/30">
	<button
		type="button"
		class="flex w-full items-center gap-2.5 px-3 py-2.5 text-left transition-colors hover:bg-muted/50"
		onclick={() => (expanded = !expanded)}
	>
		<span class="flex size-7 shrink-0 items-center justify-center rounded-lg bg-background text-muted-foreground">
			{#if tool.status === 'running'}
				<Loader2 class="size-3.5 animate-spin text-primary" />
			{:else if tool.status === 'done'}
				<CheckCircle2 class="size-3.5 text-success" />
			{:else}
				<AlertCircle class="size-3.5 text-destructive" />
			{/if}
		</span>

		<div class="min-w-0 flex-1">
			<div class="flex items-center gap-2">
				<Wrench class="size-3 text-muted-foreground" />
				<span class="truncate font-mono text-xs font-medium">{tool.name}</span>
				<span
					class={cn(
						'rounded-full px-1.5 py-0.5 text-[10px] font-medium capitalize',
						tool.status === 'running' && 'bg-primary/10 text-primary',
						tool.status === 'done' && 'bg-success/10 text-success',
						tool.status === 'error' && 'bg-destructive/10 text-destructive'
					)}
				>
					{tool.status}
				</span>
			</div>
		</div>

		<ChevronDown class={cn('size-4 shrink-0 text-muted-foreground transition-transform', expanded && 'rotate-180')} />
	</button>

	{#if expanded}
		<div class="space-y-2 border-t border-border/60 px-3 py-2.5">
			<div>
				<p class="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">Arguments</p>
				<pre class="overflow-x-auto rounded-lg bg-background p-2 font-mono text-[11px] text-muted-foreground">{tool.args}</pre>
			</div>
			{#if tool.result}
				<div>
					<p class="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">Result</p>
					<pre class="overflow-x-auto rounded-lg bg-background p-2 font-mono text-[11px] text-foreground">{tool.result}</pre>
				</div>
			{/if}
		</div>
	{/if}
</div>
