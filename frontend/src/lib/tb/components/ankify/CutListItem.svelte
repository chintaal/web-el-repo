<script lang="ts">
	/**
	 * CutListItem — one row in the CutsNavigator sidebar.
	 *
	 * Shows: thumbnail, section type badge, label, tags.
	 * Click → select in editorStore + scroll PDF to cut page.
	 */
	import type { Cut } from '$lib/api/types';
	import { apiClient } from '$lib/api/client';
	import Badge from '$lib/components/ui/badge/badge.svelte';
	import GripVertical from '@lucide/svelte/icons/grip-vertical';

	interface Props {
		cut: Cut;
		bookId: number;
		selected?: boolean;
		checked?: boolean;
		compact?: boolean;
		onSelect?: (cut: Cut) => void;
		onToggleCheck?: (cut: Cut) => void;
	}

	let {
		cut,
		bookId,
		selected = false,
		checked = false,
		compact = false,
		onSelect,
		onToggleCheck,
	}: Props = $props();

	let imageLoaded = $state(false);
	const imageUrl = $derived(cut.id > 0 ? apiClient.getCutImageURL(bookId, cut.id) : '');

	const typeColors: Record<string, string> = {
		front: 'bg-primary/15 text-primary border-primary/30',
		back: 'bg-success/15 text-success border-success/30',
		exclude: 'bg-destructive/15 text-destructive border-destructive/30',
	};

	const typeLabels: Record<string, string> = {
		front: 'Q',
		back: 'A',
		exclude: '✕',
	};

	function handleClick(e: MouseEvent) {
		if ((e.target as HTMLElement).closest('input[type="checkbox"]')) return;
		onSelect?.(cut);
	}

	function handleCheckboxChange() {
		onToggleCheck?.(cut);
	}

	const tagList = $derived(
		cut.tags ? cut.tags.split(',').map(t => t.trim()).filter(Boolean) : []
	);
</script>

<button
	type="button"
	class="group flex w-full items-start gap-2 rounded-lg px-2 py-1.5 text-left transition-colors
		{selected ? 'bg-primary/10 ring-1 ring-primary/30' : 'hover:bg-muted/60'}
		{cut.id < 0 ? 'opacity-50' : ''}"
	onclick={handleClick}
	data-cut-id={cut.id}
>
	<!-- Drag handle -->
	<div class="mt-1 flex-shrink-0 cursor-grab opacity-0 group-hover:opacity-40 transition-opacity" aria-hidden="true">
		<GripVertical class="size-3.5 text-muted-foreground" />
	</div>

	<!-- Checkbox for multi-select -->
	<div class="mt-1 flex-shrink-0">
		<input
			type="checkbox"
			checked={checked}
			onchange={handleCheckboxChange}
			class="size-3.5 rounded border-muted-foreground/40 accent-primary cursor-pointer"
			onclick={(e) => e.stopPropagation()}
		/>
	</div>

	<!-- Type badge -->
	<div class="mt-0.5 flex-shrink-0">
		<span class="inline-flex size-5 items-center justify-center rounded text-[10px] font-bold border {typeColors[cut.section_type] ?? ''}">
			{typeLabels[cut.section_type] ?? '?'}
		</span>
	</div>

	<!-- Content -->
	<div class="min-w-0 flex-1">
		<div class="flex items-center gap-1.5">
			<span class="truncate text-xs font-medium text-foreground">
				{cut.label || `p${cut.page_number}`}
			</span>
			<span class="flex-shrink-0 text-[10px] text-muted-foreground">
				#{cut.section_order}
			</span>
		</div>

		{#if cut.front_text && !compact}
			<p class="mt-0.5 truncate text-[11px] text-muted-foreground leading-tight">
				{cut.front_text.slice(0, 60)}
			</p>
		{/if}

		{#if tagList.length > 0 && !compact}
			<div class="mt-1 flex flex-wrap gap-1">
				{#each tagList.slice(0, 3) as tag}
					<span class="rounded-full bg-muted px-1.5 py-0 text-[9px] text-muted-foreground">{tag}</span>
				{/each}
				{#if tagList.length > 3}
					<span class="text-[9px] text-muted-foreground">+{tagList.length - 3}</span>
				{/if}
			</div>
		{/if}
	</div>

	<!-- Thumbnail -->
	{#if !compact && imageUrl}
		<div class="mt-0.5 flex-shrink-0 overflow-hidden rounded border bg-muted" style="width: 36px; height: 28px;">
			{#if imageLoaded}
				<img src={imageUrl} alt="" class="h-full w-full object-cover" />
			{:else}
				<img
					src={imageUrl}
					alt=""
					class="h-full w-full object-cover"
					onload={() => imageLoaded = true}
					onerror={() => imageLoaded = false}
				/>
			{/if}
		</div>
	{/if}
</button>
