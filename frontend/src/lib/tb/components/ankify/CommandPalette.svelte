<script lang="ts">
	/**
	 * CommandPalette — ⌘K command palette powered by shortcutRegistry.
	 * Enumerates all registered actions, grouped by category.
	 */
	import * as Command from '$lib/components/ui/command';
	import type { ShortcutAction } from './shortcutRegistry';

	interface Props {
		open: boolean;
		actions: ShortcutAction[];
		getShortcutFor: (id: string) => string | undefined;
		onExecute: (actionId: string) => void;
		onOpenChange?: (open: boolean) => void;
	}

	let { open = $bindable(), actions, getShortcutFor, onExecute, onOpenChange }: Props = $props();

	const categoryLabels: Record<string, string> = {
		cut: 'Cuts',
		edit: 'Edit',
		view: 'View',
		navigate: 'Navigate',
		export: 'Export'
	};

	let grouped = $derived.by(() => {
		const groups: Record<string, ShortcutAction[]> = {};
		for (const action of actions) {
			const enabled = action.enabled ? action.enabled() : true;
			if (!enabled) continue;
			const cat = action.category;
			(groups[cat] ??= []).push(action);
		}
		return groups;
	});

	function handleSelect(actionId: string) {
		open = false;
		onOpenChange?.(false);
		// Slight delay so dialog closes before action fires
		requestAnimationFrame(() => onExecute(actionId));
	}
</script>

<Command.Dialog bind:open onOpenChange={onOpenChange}>
	<Command.Input placeholder="Type a command..." />
	<Command.List>
		<Command.Empty>No commands found.</Command.Empty>
		{#each Object.entries(grouped) as [category, items]}
			<Command.Group heading={categoryLabels[category] ?? category}>
				{#each items as action}
					<Command.Item
						value={action.label}
						onSelect={() => handleSelect(action.id)}
					>
						<span class="flex-1">{action.label}</span>
						{#if getShortcutFor(action.id)}
							<Command.Shortcut>{getShortcutFor(action.id)}</Command.Shortcut>
						{/if}
					</Command.Item>
				{/each}
			</Command.Group>
		{/each}
	</Command.List>
</Command.Dialog>
