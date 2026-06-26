<script>
  import GitBranch from '@lucide/svelte/icons/git-branch';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';

  /**
   * @typedef {{ id: string, label: string, level?: number, x?: number, y?: number }} GraphNode
   * @typedef {{ from: string, to: string }} GraphEdge
   */

  /** @type {{ nodes: GraphNode[], edges: GraphEdge[], selectedId?: string, onSelect?: (id: string) => void }} */
  let { nodes = [], edges = [], selectedId = '', onSelect } = $props();

  const markerId = $derived(`arrowhead-${nodes.map((n) => n.id).join('-') || 'default'}`);

  const layoutNodes = $derived.by(() => {
    const byLevel = /** @type {Record<number, GraphNode[]>} */ ({});
    for (const node of nodes) {
      const level = node.level ?? 0;
      if (!byLevel[level]) byLevel[level] = [];
      byLevel[level].push(node);
    }

    const levels = Object.keys(byLevel).map(Number).sort((a, b) => a - b);
    const positioned = [];

    for (const level of levels) {
      const row = byLevel[level];
      const rowWidth = row.length;
      row.forEach((node, i) => {
        positioned.push({
          ...node,
          x: rowWidth === 1 ? 50 : 12 + (i / Math.max(1, rowWidth - 1)) * 76,
          y: 12 + level * 22
        });
      });
    }

    return positioned;
  });

  const nodeMap = $derived(Object.fromEntries(layoutNodes.map((n) => [n.id, n])));

  /** @param {string} fromId @param {string} toId */
  function edgePath(fromId, toId) {
    const from = nodeMap[fromId];
    const to = nodeMap[toId];
    if (!from || !to) return '';

    const x1 = from.x;
    const y1 = from.y + 4;
    const x2 = to.x;
    const y2 = to.y - 4;
    const midY = (y1 + y2) / 2;

    return `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`;
  }
</script>

<div class="prerequisite-map rounded-xl border border-border bg-card overflow-hidden">
  <div class="flex items-center justify-between border-b border-border px-4 py-3">
    <p class="flex items-center gap-2 text-sm font-semibold text-foreground">
      <GitBranch class="h-4 w-4 text-primary" />
      Prerequisite map
    </p>
    <span class="text-xs text-muted-foreground">Follow arrows left → right</span>
  </div>

  <div class="relative dot-grid bg-muted/20 p-4">
    <svg
      viewBox="0 0 100 100"
      class="aspect-[4/3] w-full"
      role="img"
      aria-label="Course topic prerequisite graph"
    >
      <defs>
        <marker id={markerId} markerWidth="4" markerHeight="4" refX="3" refY="2" orient="auto">
          <polygon points="0 0, 4 2, 0 4" fill="oklch(from var(--primary) l c h / 0.6)" />
        </marker>
      </defs>

      {#each edges as edge}
        <path
          d={edgePath(edge.from, edge.to)}
          fill="none"
          stroke="oklch(from var(--primary) l c h / 0.35)"
          stroke-width="0.6"
          stroke-dasharray="2 1"
          marker-end="url(#{markerId})"
        />
      {/each}

      {#each layoutNodes as node (node.id)}
        <g transform="translate({node.x}, {node.y})">
          <foreignObject x="-14" y="-5" width="28" height="10" overflow="visible">
            <button
              type="button"
              xmlns="http://www.w3.org/1999/xhtml"
              class="mx-auto block max-w-[5.5rem] truncate rounded-md border px-1.5 py-0.5 text-[9px] font-semibold leading-tight transition-all
                {selectedId === node.id
                  ? 'border-primary bg-primary text-primary-foreground shadow-sm'
                  : 'border-border bg-card text-foreground hover:border-primary/50 hover:bg-primary/5'}"
              onclick={() => onSelect?.(node.id)}
            >
              {node.label}
            </button>
          </foreignObject>
        </g>
      {/each}
    </svg>
  </div>

  <!-- Legend strip -->
  <div class="flex flex-wrap items-center gap-3 border-t border-border bg-muted/30 px-4 py-2.5 text-xs text-muted-foreground">
    <span class="inline-flex items-center gap-1">
      <span class="h-2 w-2 rounded-full bg-primary/40"></span>
      Prerequisite
    </span>
    <ArrowRight class="h-3 w-3" />
    <span class="inline-flex items-center gap-1">
      <span class="h-2 w-2 rounded-full bg-primary"></span>
      Unlocks next topic
    </span>
  </div>
</div>
