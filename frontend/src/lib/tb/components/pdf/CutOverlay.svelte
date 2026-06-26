<script lang="ts">
	/**
	 * CutOverlay — standalone cut overlay renderer for placing on any image.
	 *
	 * Renders one or more cuts as positioned rectangles with section type coloring,
	 * resize handles, move handles, and badges.
	 *
	 * Use this when you need cut overlays without the full UniversalPreview engine
	 * (e.g., rendering overlays on a single page image in a sidebar or modal).
	 */
	import type { Cut } from '$lib/api/types';
	import type { ResizeEdge } from '$lib/tb/stores/editorStore';

	interface Props {
		cuts: Cut[];
		selectedIds?: Set<number>;
		editable?: boolean;
		showLabels?: boolean;
		onSelect?: (cut: Cut, addToSelection: boolean) => void;
		onResizeStart?: (cut: Cut, edge: ResizeEdge) => void;
		onMoveStart?: (cut: Cut, offsetX: number, offsetY: number) => void;
	}

	let {
		cuts,
		selectedIds = new Set(),
		editable = false,
		showLabels = true,
		onSelect,
		onResizeStart,
		onMoveStart,
	}: Props = $props();

	function getCutColor(cut: Cut, selected: boolean): string {
		if (selected) return 'border-primary bg-primary/20 shadow-md';
		switch (cut.section_type) {
			case 'front': return 'border-primary/60 bg-primary/15 hover:bg-primary/25';
			case 'back': return 'border-success/60 bg-success/15 hover:bg-success/25';
			case 'exclude': return 'border-destructive/60 bg-destructive/15 hover:bg-destructive/25';
			default: return 'border-muted-foreground/40 bg-muted/10';
		}
	}

	function getBadgeColor(section_type: string): string {
		switch (section_type) {
			case 'front': return 'bg-primary text-primary-foreground';
			case 'back': return 'bg-success text-success-foreground';
			case 'exclude': return 'bg-destructive text-destructive-foreground';
			default: return 'bg-muted text-muted-foreground';
		}
	}

	function handleCutClick(event: MouseEvent, cut: Cut) {
		event.stopPropagation();
		onSelect?.(cut, event.shiftKey);
	}

	function handleResizeStart(event: MouseEvent, cut: Cut, edge: ResizeEdge) {
		event.stopPropagation();
		event.preventDefault();
		onResizeStart?.(cut, edge);
	}

	function handleMoveStart(event: MouseEvent, cut: Cut) {
		if (!editable) return;
		event.stopPropagation();
		event.preventDefault();

		const overlay = (event.currentTarget as HTMLElement).closest('[data-cut-overlay]');
		if (!overlay) return;
		const parent = overlay.parentElement;
		if (!parent) return;
		const rect = parent.getBoundingClientRect();
		const relX = (event.clientX - rect.left) / rect.width;
		const relY = (event.clientY - rect.top) / rect.height;

		onMoveStart?.(cut, relX - cut.x, relY - cut.y);
	}
</script>

{#each cuts as cut (cut.id)}
	{@const isSelected = selectedIds.has(cut.id)}
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="absolute border-2 transition-all duration-100 {getCutColor(cut, isSelected)}"
		style="left: {cut.x * 100}%; top: {cut.y * 100}%; width: {cut.width * 100}%; height: {cut.height * 100}%;"
		data-cut-overlay={cut.id}
		onmousedown={(e) => handleCutClick(e, cut)}
		role="button"
		tabindex="0"
	>
		<!-- Badge -->
		{#if showLabels}
			<span class="absolute -top-5 left-0 rounded px-1 py-0.5 text-[10px] font-medium leading-none whitespace-nowrap {getBadgeColor(cut.section_type)}">
				{cut.section_type}
				{#if cut.label}· {cut.label}{/if}
				{#if cut.origin_module}
					<span class="opacity-60">({cut.origin_module})</span>
				{/if}
			</span>
		{/if}

		{#if editable}
			<!-- Resize handles -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="absolute -top-1 left-1 right-1 h-2 cursor-n-resize"
				onmousedown={(e) => handleResizeStart(e, cut, 'top')}></div>
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="absolute -bottom-1 left-1 right-1 h-2 cursor-s-resize"
				onmousedown={(e) => handleResizeStart(e, cut, 'bottom')}></div>
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="absolute -left-1 top-1 bottom-1 w-2 cursor-w-resize"
				onmousedown={(e) => handleResizeStart(e, cut, 'left')}></div>
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="absolute -right-1 top-1 bottom-1 w-2 cursor-e-resize"
				onmousedown={(e) => handleResizeStart(e, cut, 'right')}></div>

			<!-- Move handle -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="absolute inset-2 cursor-move"
				onmousedown={(e) => handleMoveStart(e, cut)}></div>

			<!-- Selection ring -->
			{#if isSelected}
				<div class="pointer-events-none absolute -inset-px rounded border-2 border-primary border-dashed"></div>
			{/if}
		{/if}
	</div>
{/each}
