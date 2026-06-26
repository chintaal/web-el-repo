<script>
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import BookOpen from '@lucide/svelte/icons/book-open';
  import Layers from '@lucide/svelte/icons/layers';

  /**
   * @typedef {{ id: string, title: string, duration?: string, completed?: boolean, children?: TopicNode[] }} TopicNode
   */

  /** @type {{ topics: TopicNode[], selectedId?: string, onSelect?: (id: string) => void }} */
  let { topics = [], selectedId = '', onSelect } = $props();

  let expanded = $state(/** @type {Record<string, boolean>} */ ({}));

  /** @param {string} id */
  function toggle(id) {
    expanded = { ...expanded, [id]: !expanded[id] };
  }

  /** @param {string} id */
  function isExpanded(id) {
    return expanded[id] !== false;
  }
</script>

{#snippet topicRow(node, depth = 0)}
  <li class="topic-node">
    <div
      class="flex items-center gap-2 rounded-lg px-2 py-2 transition-colors
        {selectedId === node.id ? 'bg-primary/10 text-primary' : 'hover:bg-muted/60'}"
      style="padding-left: {depth * 1.25 + 0.5}rem"
    >
      {#if node.children?.length}
        <button
          type="button"
          class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-muted"
          aria-expanded={isExpanded(node.id)}
          aria-label="{isExpanded(node.id) ? 'Collapse' : 'Expand'} {node.title}"
          onclick={() => toggle(node.id)}
        >
          {#if isExpanded(node.id)}
            <ChevronDown class="h-4 w-4" />
          {:else}
            <ChevronRight class="h-4 w-4" />
          {/if}
        </button>
      {:else}
        <span class="flex h-6 w-6 shrink-0 items-center justify-center">
          <span class="h-1.5 w-1.5 rounded-full {node.completed ? 'bg-success' : 'bg-border'}"></span>
        </span>
      {/if}

      <button
        type="button"
        class="flex min-w-0 flex-1 items-center gap-2 text-left"
        onclick={() => onSelect?.(node.id)}
      >
        {#if node.children?.length}
          <Layers class="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        {:else}
          <BookOpen class="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        {/if}
        <span class="truncate text-sm font-medium {node.completed ? 'text-muted-foreground line-through' : 'text-foreground'}">
          {node.title}
        </span>
        {#if node.duration}
          <span class="ml-auto shrink-0 text-[11px] text-muted-foreground tabular-nums">{node.duration}</span>
        {/if}
      </button>
    </div>

    {#if node.children?.length && isExpanded(node.id)}
      <ul class="space-y-0.5 border-l border-border ml-5">
        {#each node.children as child (child.id)}
          {@render topicRow(child, depth + 1)}
        {/each}
      </ul>
    {/if}
  </li>
{/snippet}

<nav class="topic-hierarchy rounded-xl border border-border bg-card p-3" aria-label="Course topic hierarchy">
  <p class="mb-3 flex items-center gap-2 px-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">
    <Layers class="h-3.5 w-3.5" />
    Topic hierarchy
  </p>
  <ul class="space-y-0.5">
    {#each topics as topic (topic.id)}
      {@render topicRow(topic)}
    {/each}
  </ul>
</nav>
