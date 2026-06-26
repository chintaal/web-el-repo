<script lang="ts">
	import type { TreeNode } from '$lib/api/types';
	import { treeStore } from '$lib/tb/stores/treeStore';
	import TreeNodeRow from './TreeNodeRow.svelte';

	interface Props {
		node: TreeNode;
		depth: number;
	}
	let { node, depth }: Props = $props();

	let ts = $derived($treeStore);
	let isSelected = $derived(ts.selectedNodeId === node.node_id);
	let isExpanded = $derived(ts.expanded.has(node.node_id));
	let hasChildren = $derived(node.children.length > 0);

	let editing = $state(false);
	let draftTitle = $state('');
	let dropActive = $state(false);

	function startRename(e: Event) {
		e.stopPropagation();
		draftTitle = node.title;
		editing = true;
	}
	function commitRename() {
		editing = false;
		if (draftTitle.trim() && draftTitle !== node.title) treeStore.rename(node.node_id, draftTitle.trim());
	}

	function onDragStart(e: DragEvent) {
		e.stopPropagation();
		e.dataTransfer?.setData('text/tree-node', node.node_id);
		if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
	}
	function onDragOver(e: DragEvent) {
		e.preventDefault();
		dropActive = true;
		if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
	}
	function onDrop(e: DragEvent) {
		e.preventDefault();
		e.stopPropagation();
		dropActive = false;
		const dragged = e.dataTransfer?.getData('text/tree-node');
		if (dragged && dragged !== node.node_id) treeStore.reparent(dragged, node.node_id);
	}

	const typeBadge = (t: string) =>
		({ part: 'PT', chapter: 'CH', section: 'S', subsection: 'SS', book: 'B' } as Record<string, string>)[t] ?? '•';
</script>

<div class="select-none">
	<!-- svelte-ignore a11y_no_static_element_interactions a11y_click_events_have_key_events -->
	<div
		class="group flex items-center gap-1 rounded-md px-1.5 py-1 text-sm transition-colors
			{isSelected ? 'bg-primary/15 text-foreground ring-1 ring-primary/40' : 'hover:bg-muted/60'}
			{node.excluded ? 'opacity-50' : ''}
			{dropActive ? 'ring-2 ring-primary' : ''}"
		style="padding-left: {depth * 14 + 6}px"
		draggable="true"
		ondragstart={onDragStart}
		ondragover={onDragOver}
		ondragleave={() => (dropActive = false)}
		ondrop={onDrop}
		onclick={() => treeStore.selectNode(node.node_id)}
		role="treeitem"
		aria-selected={isSelected}
		tabindex="0"
	>
		<button
			type="button"
			class="flex h-4 w-4 shrink-0 items-center justify-center text-muted-foreground hover:text-foreground {hasChildren ? '' : 'invisible'}"
			onclick={(e) => { e.stopPropagation(); treeStore.toggleExpand(node.node_id); }}
			title={isExpanded ? 'Collapse' : 'Expand'}
		>{isExpanded ? '▾' : '▸'}</button>

		<span class="shrink-0 rounded bg-muted px-1 text-[10px] font-bold uppercase text-muted-foreground">
			{typeBadge(node.type)}
		</span>

		{#if editing}
			<!-- svelte-ignore a11y_autofocus -->
			<input
				class="min-w-0 flex-1 rounded border bg-background px-1 py-0.5 text-sm"
				bind:value={draftTitle}
				autofocus
				onclick={(e) => e.stopPropagation()}
				onblur={commitRename}
				onkeydown={(e) => { if (e.key === 'Enter') commitRename(); if (e.key === 'Escape') editing = false; }}
			/>
		{:else}
			<span class="min-w-0 flex-1 truncate" ondblclick={startRename} title={node.title}>
				{#if node.number}<span class="text-muted-foreground">{node.number}</span> {/if}{node.title}
			</span>
		{/if}

		<!-- counts -->
		{#if node.content_blocks.length > 0}
			<span class="shrink-0 text-[10px] text-muted-foreground" title="content blocks">{node.content_blocks.length}</span>
		{/if}
		{#if node.matter !== 'body'}
			<span class="shrink-0 rounded bg-warning/15 px-1 text-[10px] text-warning-foreground">{node.matter}</span>
		{/if}

		<!-- hover actions -->
		<div class="ml-auto hidden shrink-0 items-center gap-0.5 group-hover:flex">
			<button type="button" class="rounded px-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
				title="Rename" onclick={startRename}>✎</button>
			<button type="button" class="rounded px-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
				title={node.excluded ? 'Include' : 'Exclude'} onclick={(e) => { e.stopPropagation(); treeStore.setExcluded(node.node_id, !node.excluded); }}>
				{node.excluded ? '＋' : '⊘'}</button>
			<button type="button" class="rounded px-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
				title="Merge into previous sibling" onclick={(e) => { e.stopPropagation(); treeStore.mergeWithPrev(node.node_id); }}>⤴</button>
			<button type="button" class="rounded px-1 text-xs text-destructive/80 hover:bg-destructive/10 hover:text-destructive"
				title="Delete node + subtree" onclick={(e) => { e.stopPropagation(); treeStore.deleteNode(node.node_id); }}>✕</button>
		</div>
	</div>

	{#if isExpanded && hasChildren}
		<div role="group">
			{#each node.children as child (child.node_id)}
				<TreeNodeRow node={child} depth={depth + 1} />
			{/each}
		</div>
	{/if}
</div>
