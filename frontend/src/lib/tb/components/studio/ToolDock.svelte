<script lang="ts">
	/**
	 * ToolDock — floating left rail of canvas tools (Figma/Photoshop style).
	 *
	 * Active tools wire to editorStore. Region-shape tools are shown but disabled;
	 * they light up once the manual-cutter region-annotate work is folded in.
	 */
	import { editorStore, activeTool, type EditorTool } from '$lib/tb/stores/editorStore';
	import * as Tooltip from '$lib/components/ui/tooltip/index.js';
	import MousePointer2 from '@lucide/svelte/icons/mouse-pointer-2';
	import SquareDashed from '@lucide/svelte/icons/square-dashed';
	import Hand from '@lucide/svelte/icons/hand';
	import PenLine from '@lucide/svelte/icons/pen-line';
	import type { Component } from 'svelte';

	interface Props {
		onAnnotate?: () => void;
	}
	let { onAnnotate }: Props = $props();

	interface ToolDef {
		id: EditorTool;
		label: string;
		icon: Component;
	}

	const tools: ToolDef[] = [
		{ id: 'select', label: 'Select & move (V)', icon: MousePointer2 },
		{ id: 'draw', label: 'Draw cut (D)', icon: SquareDashed },
		{ id: 'pan', label: 'Pan (H)', icon: Hand }
	];

</script>

<div
	class="flex flex-col items-center gap-1 rounded-xl border bg-background/95 p-1 shadow-lg backdrop-blur"
>
	{#each tools as tool (tool.id)}
		<Tooltip.Root>
			<Tooltip.Trigger>
				<button
					class="flex size-9 items-center justify-center rounded-lg transition-colors {$activeTool ===
					tool.id
						? 'bg-primary text-primary-foreground'
						: 'text-muted-foreground hover:bg-accent hover:text-foreground'}"
					onclick={() => editorStore.setTool(tool.id)}
					aria-label={tool.label}
					aria-pressed={$activeTool === tool.id}
				>
					<tool.icon class="size-4" />
				</button>
			</Tooltip.Trigger>
			<Tooltip.Content side="right">{tool.label}</Tooltip.Content>
		</Tooltip.Root>
	{/each}

	<div class="my-0.5 h-px w-6 bg-border"></div>

	<Tooltip.Root>
		<Tooltip.Trigger>
			<button
				type="button"
				class="flex size-9 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
				onclick={() => onAnnotate?.()}
				aria-label="Annotate Q/A regions"
			>
				<PenLine class="size-4" />
			</button>
		</Tooltip.Trigger>
		<Tooltip.Content side="right">Annotate Q/A regions</Tooltip.Content>
	</Tooltip.Root>
</div>
