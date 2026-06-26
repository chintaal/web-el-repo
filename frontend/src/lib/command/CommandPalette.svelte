<script lang="ts">
	// The universal ⌘K palette. Mounted once in the shell; reachable everywhere.
	// Navigation + actions + an "Ask AI" fallthrough, ranked by recency/frequency.
	import * as Command from '$lib/components/ui/command';
	import { commands } from '$lib/command/command.svelte';
	import { aiSession } from '$lib/stores/aiSession.svelte';
	import { toast } from '$lib/stores/toast';
	import Sparkles from '@lucide/svelte/icons/sparkles';

	function onKeydown(e: KeyboardEvent) {
		if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
			e.preventDefault();
			commands.toggle();
		}
	}

	const grouped = $derived.by(() => {
		const order: string[] = [];
		const byGroup: Record<string, typeof commands.results> = {};
		for (const c of commands.results) {
			const key = c.group ?? 'Commands';
			if (!byGroup[key]) {
				byGroup[key] = [];
				order.push(key);
			}
			byGroup[key].push(c);
		}
		return order.map((key) => [key, byGroup[key]] as const);
	});

	function askAI() {
		const q = commands.query.trim();
		commands.close();
		aiSession.ask(q);
		toast.info(`Asked AI: ${q}`);
	}
</script>

<svelte:window onkeydown={onKeydown} />

<Command.Dialog bind:open={commands.open}>
	<Command.Input placeholder="Search or run a command…" bind:value={commands.query} />
	<Command.List>
		<Command.Empty>No results.</Command.Empty>
		{#each grouped as [group, items]}
			<Command.Group heading={group}>
				{#each items as c (c.id)}
					<Command.Item value={`${c.title} ${c.keywords ?? ''}`} onSelect={() => commands.run(c.id)}>
						<span class="flex-1">{c.title}</span>
						{#if c.shortcut}<Command.Shortcut>{c.shortcut}</Command.Shortcut>{/if}
					</Command.Item>
				{/each}
			</Command.Group>
		{/each}
		{#if commands.query.trim()}
			<Command.Group heading="AI">
				<Command.Item value={`ask ai ${commands.query}`} onSelect={askAI}>
					<Sparkles class="mr-2 size-4" />
					<span class="flex-1">Ask AI about “{commands.query}”</span>
				</Command.Item>
			</Command.Group>
		{/if}
	</Command.List>
</Command.Dialog>
