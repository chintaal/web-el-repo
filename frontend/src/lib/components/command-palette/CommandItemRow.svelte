<script lang="ts">
	import type { Command as Cmd } from '$lib/command/command.svelte';
	import * as CommandUI from '$lib/components/ui/command';
	import CommandHighlight from './CommandHighlight.svelte';
	import { iconForCommand } from './command-icons';

	let {
		cmd,
		query = '',
		onSelect
	}: {
		cmd: Cmd;
		query?: string;
		onSelect: () => void;
	} = $props();

	const Icon = $derived(iconForCommand(cmd));
</script>

<CommandUI.Item
	value={`${cmd.title} ${cmd.keywords ?? ''} ${cmd.description ?? ''}`}
	{onSelect}
>
	<Icon class="text-muted-foreground size-4 shrink-0" />
	<div class="flex min-w-0 flex-1 flex-col gap-0.5">
		<span class="truncate">
			<CommandHighlight text={cmd.title} {query} />
		</span>
		{#if cmd.description}
			<span class="text-muted-foreground truncate text-xs">{cmd.description}</span>
		{/if}
	</div>
	{#if cmd.shortcut}
		<CommandUI.Shortcut>{cmd.shortcut}</CommandUI.Shortcut>
	{/if}
</CommandUI.Item>
