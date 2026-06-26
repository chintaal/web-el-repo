<script lang="ts">
	import { tick } from 'svelte';
	import ChatMessage, { type ChatMessageData } from '$lib/zetta/components/ChatMessage.svelte';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Textarea } from '$lib/components/ui/textarea/index.js';
	import { cn } from '$lib/utils.js';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Send from '@lucide/svelte/icons/send';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Plus from '@lucide/svelte/icons/plus';
	import Bot from '@lucide/svelte/icons/bot';

	let input = $state('');
	let sending = $state(false);
	let scrollEl: HTMLDivElement | undefined = $state();

	const starterMessages: ChatMessageData[] = [
		{
			id: 'welcome',
			role: 'assistant',
			content:
				"I'm Zetta — your cross-app learning agent. Ask me to summarize a chapter, plan a study session, or inspect your library pipeline.",
			timestamp: new Date(Date.now() - 120_000)
		},
		{
			id: 'demo-user',
			role: 'user',
			content: 'What books in my library still need chapter detection?',
			timestamp: new Date(Date.now() - 90_000)
		},
		{
			id: 'demo-assistant',
			role: 'assistant',
			content:
				'I checked your library workspace. Two books are uploaded but have no detected chapters yet. I can walk you through the Structure step for each.',
			timestamp: new Date(Date.now() - 60_000),
			toolCalls: [
				{
					id: 'tc-1',
					name: 'library.list_books',
					args: JSON.stringify({ filter: 'missing_chapters' }, null, 2),
					status: 'done',
					result: JSON.stringify(
						{ count: 2, titles: ['Operating Systems', 'Linear Algebra'] },
						null,
						2
					)
				},
				{
					id: 'tc-2',
					name: 'pipeline.get_status',
					args: JSON.stringify({ book_ids: [12, 18] }, null, 2),
					status: 'done',
					result: JSON.stringify({ step: 'structure', ready: false }, null, 2)
				}
			]
		}
	];

	let messages = $state<ChatMessageData[]>([...starterMessages]);

	async function scrollToBottom() {
		await tick();
		if (scrollEl) scrollEl.scrollTop = scrollEl.scrollHeight;
	}

	async function sendMessage() {
		const text = input.trim();
		if (!text || sending) return;

		const userMessage: ChatMessageData = {
			id: crypto.randomUUID(),
			role: 'user',
			content: text,
			timestamp: new Date()
		};
		messages = [...messages, userMessage];
		input = '';
		sending = true;
		await scrollToBottom();
		await tick();

		const assistantMessage: ChatMessageData = {
			id: crypto.randomUUID(),
			role: 'assistant',
			content:
				"Here's a draft plan based on your request. Tool calls below show what I'd run against your Cogito workspace (stubbed for now).",
			timestamp: new Date(),
			toolCalls: [
				{
					id: crypto.randomUUID(),
					name: 'zetta.plan_action',
					args: JSON.stringify({ query: text, apps: ['library', 'timetunes'] }, null, 2),
					status: 'done',
					result: JSON.stringify({ steps: 3, confidence: 0.82 }, null, 2)
				}
			]
		};
		messages = [...messages, assistantMessage];
		sending = false;
		await scrollToBottom();
	}

	function handleKeydown(e: KeyboardEvent) {
		if (e.key === 'Enter' && !e.shiftKey) {
			e.preventDefault();
			sendMessage();
		}
	}

	function newChat() {
		messages = [
			{
				id: crypto.randomUUID(),
				role: 'assistant',
				content: 'Fresh session started. What would you like to explore?',
				timestamp: new Date()
			}
		];
	}
</script>

<div class="mx-auto flex h-[calc(100svh-0px)] max-w-4xl flex-col px-4 py-6 sm:px-6">
	<header class="mb-4 flex shrink-0 items-center justify-between gap-4">
		<div class="flex items-center gap-3">
			<span class="inline-flex size-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600 text-white shadow-sm">
				<Sparkles class="size-5" />
			</span>
			<div>
				<h1 class="font-display text-xl font-bold tracking-tight">Zetta</h1>
				<p class="text-xs text-muted-foreground">Agent chat across your Cogito workspace</p>
			</div>
		</div>
		<Button variant="outline" size="sm" class="gap-1.5" onclick={newChat}>
			<Plus class="size-3.5" />
			New chat
		</Button>
	</header>

	<div
		bind:this={scrollEl}
		class="min-h-0 flex-1 space-y-6 overflow-y-auto rounded-xl border border-border/70 bg-muted/20 p-4"
	>
		{#each messages as message (message.id)}
			<ChatMessage {message} />
		{/each}

		{#if sending}
			<div class="flex items-center gap-2 text-sm text-muted-foreground">
				<Loader2 class="size-4 animate-spin text-primary" />
				<span>Zetta is thinking…</span>
			</div>
		{/if}
	</div>

	<div class="mt-4 shrink-0 rounded-xl border border-border/70 bg-card p-3 shadow-[var(--shadow-xs)]">
		<div class="flex gap-2">
			<Textarea
				bind:value={input}
				placeholder="Ask Zetta anything about your books, habits, or schedule…"
				class="min-h-[52px] max-h-32 resize-none border-0 bg-transparent px-1 shadow-none focus-visible:ring-0"
				onkeydown={handleKeydown}
				disabled={sending}
			/>
			<Button
				size="icon"
				class={cn('size-10 shrink-0 self-end', !input.trim() && 'opacity-50')}
				disabled={!input.trim() || sending}
				onclick={sendMessage}
				aria-label="Send message"
			>
				{#if sending}
					<Loader2 class="size-4 animate-spin" />
				{:else}
					<Send class="size-4" />
				{/if}
			</Button>
		</div>
		<p class="mt-2 flex items-center gap-1.5 px-1 text-[10px] text-muted-foreground">
			<Bot class="size-3" />
			Tool calls are visualized below assistant replies · backend wiring coming soon
		</p>
	</div>
</div>
