<script lang="ts">
	import { cn } from '$lib/utils.js';
	import Bot from '@lucide/svelte/icons/bot';
	import User from '@lucide/svelte/icons/user';
	import ToolCallStub from './ToolCallStub.svelte';

	export interface ToolCall {
		id: string;
		name: string;
		args: string;
		status: 'running' | 'done' | 'error';
		result?: string;
	}

	export interface ChatMessageData {
		id: string;
		role: 'user' | 'assistant' | 'system';
		content: string;
		timestamp: Date;
		toolCalls?: ToolCall[];
	}

	interface Props {
		message: ChatMessageData;
	}

	let { message }: Props = $props();

	let isUser = $derived(message.role === 'user');
	let timeLabel = $derived(
		message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
	);
</script>

<div class={cn('flex gap-3', isUser ? 'flex-row-reverse' : 'flex-row')}>
	<div
		class={cn(
			'flex size-8 shrink-0 items-center justify-center rounded-full border',
			isUser
				? 'border-primary/20 bg-primary/10 text-primary'
				: 'border-border bg-muted text-muted-foreground'
		)}
	>
		{#if isUser}
			<User class="size-4" />
		{:else}
			<Bot class="size-4" />
		{/if}
	</div>

	<div class={cn('flex max-w-[min(100%,42rem)] flex-col gap-2', isUser ? 'items-end' : 'items-start')}>
		<div
			class={cn(
				'rounded-2xl px-4 py-2.5 text-sm leading-relaxed shadow-[var(--shadow-xs)]',
				isUser
					? 'rounded-tr-md bg-primary text-primary-foreground'
					: 'rounded-tl-md border border-border/70 bg-card text-foreground'
			)}
		>
			<p class="whitespace-pre-wrap">{message.content}</p>
		</div>

		{#if message.toolCalls?.length}
			<div class="flex w-full flex-col gap-2">
				{#each message.toolCalls as tool (tool.id)}
					<ToolCallStub {tool} />
				{/each}
			</div>
		{/if}

		<span class="px-1 text-[10px] tabular-nums text-muted-foreground/60">{timeLabel}</span>
	</div>
</div>
