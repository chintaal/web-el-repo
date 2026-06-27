<script lang="ts">
	/**
	 * EditorHeader — slim top toolbar for the studio editor.
	 * Book/stats · mode switch (Cuts active; Tree arrives in Phase 3) · undo/redo ·
	 * Run (placeholder until Phase 2) · Export · ⌘K · panel toggles · settings.
	 */
	import { cutStore } from '$lib/tb/stores/cutStore';
	import type { EditorMode } from '$lib/tb/stores/editorStore';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Tooltip from '$lib/components/ui/tooltip/index.js';
	import Layers from '@lucide/svelte/icons/layers';
	import Network from '@lucide/svelte/icons/network';
	import Undo2 from '@lucide/svelte/icons/undo-2';
	import Redo2 from '@lucide/svelte/icons/redo-2';
	import Play from '@lucide/svelte/icons/play';
	import Download from '@lucide/svelte/icons/download';
	import Command from '@lucide/svelte/icons/command';
	import Settings from '@lucide/svelte/icons/settings';
	import PanelLeftClose from '@lucide/svelte/icons/panel-left-close';
	import PanelLeftOpen from '@lucide/svelte/icons/panel-left-open';
	import PanelRightClose from '@lucide/svelte/icons/panel-right-close';
	import PanelRightOpen from '@lucide/svelte/icons/panel-right-open';

	interface Props {
		mode: EditorMode;
		onSetMode: (mode: EditorMode) => void;
		totalPages: number;
		frontCount: number;
		backCount: number;
		cardCount: number;
		leftOpen: boolean;
		rightOpen: boolean;
		exporting: boolean;
		canExport: boolean;
		onToggleLeft: () => void;
		onToggleRight: () => void;
		onCommand: () => void;
		onRun: () => void;
		onExport: () => void;
		onSettings: () => void;
	}

	let {
		mode,
		onSetMode,
		totalPages,
		frontCount,
		backCount,
		cardCount,
		leftOpen,
		rightOpen,
		exporting,
		canExport,
		onToggleLeft,
		onToggleRight,
		onCommand,
		onRun,
		onExport,
		onSettings
	}: Props = $props();
</script>

<div class="flex items-center gap-3 border-b bg-background px-3 py-2">
	<!-- Panel toggles -->
	<div class="flex items-center gap-0.5">
		<Button variant="ghost" size="icon" class="size-8" onclick={onToggleLeft} aria-label="Toggle left panel">
			{#if leftOpen}<PanelLeftClose class="size-4" />{:else}<PanelLeftOpen class="size-4" />{/if}
		</Button>
	</div>

	<!-- Mode switch -->
	<div class="flex items-center rounded-lg border bg-muted/40 p-0.5">
		<button
			type="button"
			class="flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors {mode ===
			'cuts'
				? 'bg-background shadow-sm'
				: 'text-muted-foreground hover:text-foreground'}"
			aria-pressed={mode === 'cuts'}
			onclick={() => onSetMode('cuts')}
		>
			<Layers class="size-3.5" />Cuts
		</button>
		<button
			type="button"
			class="flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors {mode ===
			'tree'
				? 'bg-background shadow-sm'
				: 'text-muted-foreground hover:text-foreground'}"
			aria-pressed={mode === 'tree'}
			onclick={() => onSetMode('tree')}
		>
			<Network class="size-3.5" />Tree
		</button>
	</div>

	{#if mode === 'cuts'}
		<!-- Stats -->
		<div class="flex items-center gap-2 text-[11px] text-muted-foreground">
			<span>{totalPages}p</span>
			<span class="opacity-40">·</span>
			<span class="flex items-center gap-1"><span class="inline-block size-1.5 rounded-full bg-primary"></span>{frontCount}</span>
			<span class="flex items-center gap-1"><span class="inline-block size-1.5 rounded-full bg-success"></span>{backCount}</span>
			<span class="opacity-40">·</span>
			<span class="font-medium text-foreground">{cardCount} cards</span>
		</div>
	{/if}

	<div class="ml-auto flex items-center gap-1">
		{#if mode === 'cuts'}
		<!-- Undo / redo -->
		<Tooltip.Root>
			<Tooltip.Trigger>
				<Button variant="ghost" size="icon" class="size-8" onclick={() => cutStore.undo()} aria-label="Undo">
					<Undo2 class="size-4" />
				</Button>
			</Tooltip.Trigger>
			<Tooltip.Content>Undo (⌘Z)</Tooltip.Content>
		</Tooltip.Root>
		<Tooltip.Root>
			<Tooltip.Trigger>
				<Button variant="ghost" size="icon" class="size-8" onclick={() => cutStore.redo()} aria-label="Redo">
					<Redo2 class="size-4" />
				</Button>
			</Tooltip.Trigger>
			<Tooltip.Content>Redo (⇧⌘Z)</Tooltip.Content>
		</Tooltip.Root>

		<div class="mx-1 h-5 w-px bg-border"></div>

		<!-- Run -->
		<Tooltip.Root>
			<Tooltip.Trigger>
				<Button variant="outline" size="sm" class="h-8 gap-1.5" onclick={onRun}>
					<Play class="size-3.5" />Run
				</Button>
			</Tooltip.Trigger>
			<Tooltip.Content>Run an algorithm — auto-detect cuts or detect chapters (R)</Tooltip.Content>
		</Tooltip.Root>

		<!-- Export -->
		<Button size="sm" class="h-8 gap-1.5" onclick={onExport} disabled={exporting || !canExport}>
			<Download class="size-3.5" />{exporting ? 'Exporting…' : 'Export'}
		</Button>

		<div class="mx-1 h-5 w-px bg-border"></div>
		{/if}

		<Tooltip.Root>
			<Tooltip.Trigger>
				<Button variant="ghost" size="icon" class="size-8" onclick={onCommand} aria-label="Command palette">
					<Command class="size-4" />
				</Button>
			</Tooltip.Trigger>
			<Tooltip.Content>Command palette (⌘K)</Tooltip.Content>
		</Tooltip.Root>
		<Button variant="ghost" size="icon" class="size-8" onclick={onSettings} aria-label="Settings">
			<Settings class="size-4" />
		</Button>
		<Button variant="ghost" size="icon" class="size-8" onclick={onToggleRight} aria-label="Toggle right panel">
			{#if rightOpen}<PanelRightClose class="size-4" />{:else}<PanelRightOpen class="size-4" />{/if}
		</Button>
	</div>
</div>
