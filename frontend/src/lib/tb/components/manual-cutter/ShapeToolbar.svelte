<script lang="ts">
	import type { RegionRole, RegionShape } from '$lib/tb/types/manual-cutter';
	import { Button } from '$lib/components/ui/button/index.js';
	import Square from '@lucide/svelte/icons/square';
	import Triangle from '@lucide/svelte/icons/triangle';
	import Pencil from '@lucide/svelte/icons/pencil';
	import HelpCircle from '@lucide/svelte/icons/help-circle';
	import Lightbulb from '@lucide/svelte/icons/lightbulb';

	interface Props {
		activeShape: RegionShape;
		activeRole: RegionRole;
		onShapeChange: (shape: RegionShape) => void;
		onRoleChange: (role: RegionRole) => void;
		onClearRole?: () => void;
	}

	let { activeShape, activeRole, onShapeChange, onRoleChange, onClearRole }: Props = $props();

	const shapes: { id: RegionShape; label: string; icon: typeof Square }[] = [
		{ id: 'rectangle', label: 'Rectangle', icon: Square },
		{ id: 'polygon', label: 'Freeform', icon: Pencil },
		{ id: 'triangle', label: 'Triangle', icon: Triangle }
	];
</script>

<div class="flex flex-wrap items-center gap-2">
	<div class="flex items-center gap-1 rounded-lg border bg-muted/30 p-1">
		{#each shapes as shape (shape.id)}
			{@const Icon = shape.icon}
			<Button
				variant={activeShape === shape.id ? 'default' : 'ghost'}
				size="sm"
				class="h-7 gap-1 px-2 text-xs"
				onclick={() => onShapeChange(shape.id)}
			>
				<Icon class="size-3.5" />
				{shape.label}
			</Button>
		{/each}
	</div>

	<div class="h-6 w-px bg-border"></div>

	<div class="flex items-center gap-1 rounded-lg border bg-muted/30 p-1">
		<Button
			variant={activeRole === 'question' ? 'default' : 'ghost'}
			size="sm"
			class="h-7 gap-1 px-2 text-xs {activeRole === 'question' ? 'bg-primary' : ''}"
			onclick={() => onRoleChange('question')}
		>
			<HelpCircle class="size-3.5" />
			Question
		</Button>
		<Button
			variant={activeRole === 'answer' ? 'default' : 'ghost'}
			size="sm"
			class="h-7 gap-1 px-2 text-xs {activeRole === 'answer' ? 'bg-success hover:bg-success/90' : ''}"
			onclick={() => onRoleChange('answer')}
		>
			<Lightbulb class="size-3.5" />
			Answer
		</Button>
		{#if onClearRole}
			<Button variant="ghost" size="sm" class="h-7 px-2 text-xs text-muted-foreground" onclick={onClearRole}>
				Clear
			</Button>
		{/if}
	</div>
</div>
