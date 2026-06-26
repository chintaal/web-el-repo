<script lang="ts">
	/**
	 * BulkActionBar — appears when multiple cuts are selected.
	 * Supports: batch delete, batch set type, batch tag.
	 */
	import { Button } from '$lib/components/ui/button/index.js';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Tag from '@lucide/svelte/icons/tag';

	interface Props {
		selectedCount: number;
		onBatchDelete?: () => void;
		onBatchSetType?: (type: 'front' | 'back' | 'exclude') => void;
		onBatchTag?: () => void;
		onDeselectAll?: () => void;
	}

	let {
		selectedCount,
		onBatchDelete,
		onBatchSetType,
		onDeselectAll,
	}: Props = $props();
</script>

{#if selectedCount > 1}
	<div class="flex items-center gap-1.5 rounded-lg border bg-card px-2.5 py-1.5 shadow-sm">
		<span class="text-xs font-medium text-muted-foreground mr-1">
			{selectedCount} selected
		</span>

		<div class="h-4 w-px bg-border"></div>

		<Button variant="ghost" size="sm" class="h-6 px-2 text-xs" onclick={() => onBatchSetType?.('front')}>
			Q
		</Button>
		<Button variant="ghost" size="sm" class="h-6 px-2 text-xs" onclick={() => onBatchSetType?.('back')}>
			A
		</Button>
		<Button variant="ghost" size="sm" class="h-6 px-2 text-xs" onclick={() => onBatchSetType?.('exclude')}>
			✕
		</Button>

		<div class="h-4 w-px bg-border"></div>

		<Button
			variant="ghost"
			size="sm"
			class="h-6 px-2 text-xs text-destructive hover:text-destructive"
			onclick={onBatchDelete}
		>
			<Trash2 class="size-3" />
		</Button>

		<div class="h-4 w-px bg-border"></div>

		<button
			type="button"
			class="text-[10px] text-muted-foreground hover:text-foreground"
			onclick={onDeselectAll}
		>
			Clear
		</button>
	</div>
{/if}
