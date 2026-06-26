<script lang="ts">
	// The universal ⌘K palette. Mounted once in the shell; reachable everywhere.
	// Navigation + actions + an "Ask AI" fallthrough, ranked by recency/frequency.
	import * as Command from '$lib/components/ui/command';
	import CommandItemRow from '$lib/components/command-palette/CommandItemRow.svelte';
	import CommandPaletteFooter from '$lib/components/command-palette/CommandPaletteFooter.svelte';
	import {
		commands,
		GROUP_ORDER,
		type Command as Cmd
	} from '$lib/command/command.svelte';
	import { aiSession } from '$lib/stores/aiSession.svelte';
	import { toast } from '$lib/stores/toast';
	import SearchX from '@lucide/svelte/icons/search-x';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import { SvelteSet } from 'svelte/reactivity';

	function onKeydown(e: KeyboardEvent) {
		if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
			e.preventDefault();
			commands.toggle();
		}
	}

	const isSearching = $derived(commands.query.trim().length > 0);

	const pinnedIds = $derived.by(() => {
		const ids = new SvelteSet<string>();
		if (!isSearching) {
			for (const c of commands.recent) ids.add(c.id);
			for (const c of commands.quickActions) ids.add(c.id);
		}
		return ids;
	});

	function groupItems(items: Cmd[]): [string, Cmd[]][] {
		const order: string[] = [];
		const byGroup: Record<string, Cmd[]> = {};
		for (const c of items) {
			const key = c.group ?? 'Commands';
			if (!byGroup[key]) {
				byGroup[key] = [];
				order.push(key);
			}
			byGroup[key].push(c);
		}
		order.sort((a, b) => {
			const ai = GROUP_ORDER.indexOf(a as (typeof GROUP_ORDER)[number]);
			const bi = GROUP_ORDER.indexOf(b as (typeof GROUP_ORDER)[number]);
			return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
		});
		return order.map((key) => [key, byGroup[key]] as const);
	}

	const mainGroups = $derived.by(() => {
		const pool = isSearching
			? commands.results
			: commands.results.filter((c) => !pinnedIds.has(c.id));
		return groupItems(pool);
	});

	function askAI() {
		const q = commands.query.trim();
		commands.close();
		aiSession.ask(q);
		toast.info(`Asked AI: ${q}`);
	}

	function run(id: string) {
		commands.run(id);
	}
</script>

<svelte:window onkeydown={onKeydown} />

<Command.Dialog bind:open={commands.open}>
	<Command.Input placeholder="Search commands, apps, and actions…" bind:value={commands.query} />
	<Command.List class="max-h-[min(420px,50vh)]">
		<Command.Empty>
			<div class="flex flex-col items-center gap-2 px-4 py-8 text-center">
				<SearchX class="text-muted-foreground/40 size-8" />
				<p class="text-sm font-medium">No matching commands</p>
				<p class="text-muted-foreground max-w-xs text-xs leading-relaxed">
					{#if isSearching}
						Try different keywords, or ask AI about your query below.
					{:else}
						Type to search across apps, pages, and actions.
					{/if}
				</p>
			</div>
		</Command.Empty>

		{#if !isSearching && commands.recent.length > 0}
			<Command.Group heading="Recent">
				{#each commands.recent as c (c.id)}
					<CommandItemRow cmd={c} query={commands.query} onSelect={() => run(c.id)} />
				{/each}
			</Command.Group>
		{/if}

		{#if !isSearching && commands.quickActions.length > 0}
			<Command.Group heading="Quick Actions">
				{#each commands.quickActions as c (c.id)}
					<CommandItemRow cmd={c} query={commands.query} onSelect={() => run(c.id)} />
				{/each}
			</Command.Group>
		{/if}

		{#each mainGroups as [group, items] (group)}
			<Command.Group heading={group}>
				{#each items as c (c.id)}
					<CommandItemRow cmd={c} query={commands.query} onSelect={() => run(c.id)} />
				{/each}
			</Command.Group>
		{/each}

		{#if isSearching}
			<Command.Group heading="AI">
				<Command.Item value={`ask ai ${commands.query}`} onSelect={askAI}>
					<Sparkles class="text-primary size-4 shrink-0" />
					<div class="flex min-w-0 flex-1 flex-col gap-0.5">
						<span class="truncate">Ask AI about “{commands.query}”</span>
						<span class="text-muted-foreground text-xs">Get help across all Cogito apps</span>
					</div>
				</Command.Item>
			</Command.Group>
		{/if}
	</Command.List>

	{#if !isSearching}
		<p class="text-muted-foreground border-t px-3 py-2 text-center text-[11px]">
			Start typing to search · Recent commands appear here after you use them
		</p>
	{/if}

	<CommandPaletteFooter />
</Command.Dialog>
