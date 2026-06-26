<script lang="ts">
	import { treeStore } from '$lib/tb/stores/treeStore';
	import TreeNodeRow from './TreeNodeRow.svelte';

	let ts = $derived($treeStore);
	let tree = $derived(ts.tree);
</script>

<div class="flex h-full flex-col">
	<!-- toolbar -->
	<div class="flex items-center justify-between gap-2 border-b px-3 py-2 text-xs text-muted-foreground">
		<div class="flex items-center gap-2">
			{#if tree}
				<span class="font-medium text-foreground">{tree.node_count}</span> nodes
				<span class="font-medium text-foreground">{tree.block_count}</span> blocks
				<span class="font-medium text-foreground">{tree.figure_count}</span> figs
			{/if}
		</div>
		<div class="flex items-center gap-1">
			<button type="button" class="rounded px-1.5 py-0.5 hover:bg-muted" title="Expand all"
				onclick={() => treeStore.expandAll()}>⊞</button>
			<button type="button" class="rounded px-1.5 py-0.5 hover:bg-muted" title="Collapse all"
				onclick={() => treeStore.collapseAll()}>⊟</button>
			<button type="button"
				class="rounded px-1.5 py-0.5 hover:bg-muted {ts.scopeWholeBook ? 'text-primary' : ''}"
				title="Toggle whole-book view in the preview"
				onclick={() => treeStore.toggleScope()}>{ts.scopeWholeBook ? 'Book' : 'Node'}</button>
		</div>
	</div>

	<!-- tree -->
	<div class="min-h-0 flex-1 overflow-y-auto px-1.5 py-1.5" role="tree" aria-label="Document structure">
		{#if tree}
			{#each tree.root.children as node (node.node_id)}
				<TreeNodeRow {node} depth={0} />
			{/each}
			{#if tree.root.children.length === 0}
				<p class="px-3 py-6 text-center text-sm text-muted-foreground">No structure detected.</p>
			{/if}
		{/if}
	</div>
</div>
