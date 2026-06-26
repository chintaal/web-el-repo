<script lang="ts">
	/**
	 * EditorToolbar — reusable toolbar for the universal editor.
	 *
	 * Shows: tool selection, section type, snap toggle, zoom controls, undo/redo.
	 */
	import { editorStore } from '$lib/tb/stores/editorStore';
	import { previewStore } from '$lib/tb/stores/previewStore';
	import { cutStore } from '$lib/tb/stores/cutStore';
	import MousePointerClick from '@lucide/svelte/icons/mouse-pointer-click';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Hand from '@lucide/svelte/icons/hand';
	import Undo2 from '@lucide/svelte/icons/undo-2';
	import Redo2 from '@lucide/svelte/icons/redo-2';
	import Magnet from '@lucide/svelte/icons/magnet';

	let editor = $derived($editorStore);
	let preview = $derived($previewStore);
</script>

<div class="flex flex-wrap items-center gap-1 rounded-lg border bg-card p-1 shadow-sm">
	<!-- Tool selection -->
	<div class="flex items-center gap-0.5 rounded-md border bg-background p-0.5">
		<button
			type="button"
			class="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition
				{editor.tool === 'select' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted'}"
			onclick={() => editorStore.setTool('select')}
			title="Select (V)"
		>
			<MousePointerClick class="size-3.5" />
			Select
		</button>
		<button
			type="button"
			class="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition
				{editor.tool === 'draw' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted'}"
			onclick={() => editorStore.setTool('draw')}
			title="Draw (D)"
		>
			<Pencil class="size-3.5" />
			Draw
		</button>
		<button
			type="button"
			class="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition
				{editor.tool === 'pan' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted'}"
			onclick={() => editorStore.setTool('pan')}
			title="Pan (H)"
		>
			<Hand class="size-3.5" />
			Pan
		</button>
	</div>

	<span class="mx-0.5 h-5 w-px bg-border"></span>

	<!-- Section type for draw -->
	{#if editor.tool === 'draw'}
		<div class="flex items-center gap-0.5 rounded-md border bg-background p-0.5">
			<button
				type="button"
				class="rounded px-2 py-1 text-xs font-medium transition
					{editor.sectionDrawMode === 'front' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted'}"
				onclick={() => editorStore.setSectionDrawMode('front')}
			>Front</button>
			<button
				type="button"
				class="rounded px-2 py-1 text-xs font-medium transition
					{editor.sectionDrawMode === 'back' ? 'bg-success text-success-foreground' : 'text-muted-foreground hover:bg-muted'}"
				onclick={() => editorStore.setSectionDrawMode('back')}
			>Back</button>
			<button
				type="button"
				class="rounded px-2 py-1 text-xs font-medium transition
					{editor.sectionDrawMode === 'exclude' ? 'bg-destructive text-destructive-foreground' : 'text-muted-foreground hover:bg-muted'}"
				onclick={() => editorStore.setSectionDrawMode('exclude')}
			>Exclude</button>
		</div>

		<span class="mx-0.5 h-5 w-px bg-border"></span>
	{/if}

	<!-- Snap -->
	<button
		type="button"
		class="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition
			{editor.snapEnabled ? 'bg-warning/10 text-warning-foreground' : 'text-muted-foreground hover:bg-muted'}"
		onclick={() => editorStore.setSnapEnabled(!editor.snapEnabled)}
		title="Toggle snap"
	>
		<Magnet class="size-3.5" />
		Snap
	</button>

	<span class="mx-0.5 h-5 w-px bg-border"></span>

	<!-- Zoom -->
	<div class="flex items-center gap-0.5">
		<button
			type="button"
			class="rounded px-1.5 py-1 text-xs text-muted-foreground hover:bg-muted"
			onclick={() => previewStore.zoomOut()}
		>−</button>
		<span class="min-w-[3rem] text-center text-xs text-muted-foreground">
			{Math.round(preview.zoom * 100)}%
		</span>
		<button
			type="button"
			class="rounded px-1.5 py-1 text-xs text-muted-foreground hover:bg-muted"
			onclick={() => previewStore.zoomIn()}
		>+</button>
		<button
			type="button"
			class="rounded px-1.5 py-1 text-[10px] text-muted-foreground hover:bg-muted"
			onclick={() => previewStore.resetZoom()}
		>Reset</button>
	</div>

	<span class="mx-0.5 h-5 w-px bg-border"></span>

	<!-- Undo / Redo -->
	<div class="flex items-center gap-0.5">
		<button
			type="button"
			class="rounded p-1 text-muted-foreground transition hover:bg-muted disabled:opacity-30"
			onclick={() => cutStore.undo()}
			disabled={!cutStore.canUndo}
			title="Undo (⌘Z)"
		>
			<Undo2 class="size-3.5" />
		</button>
		<button
			type="button"
			class="rounded p-1 text-muted-foreground transition hover:bg-muted disabled:opacity-30"
			onclick={() => cutStore.redo()}
			disabled={!cutStore.canRedo}
			title="Redo (⌘⇧Z)"
		>
			<Redo2 class="size-3.5" />
		</button>
	</div>
</div>
