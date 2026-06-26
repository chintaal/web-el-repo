<script>
  import Star from '@lucide/svelte/icons/star';
  import Clock from '@lucide/svelte/icons/clock';
  import ExternalLink from '@lucide/svelte/icons/external-link';
  import GraduationCap from '@lucide/svelte/icons/graduation-cap';

  /**
   * @type {{
   *   title: string,
   *   platform: string,
   *   duration: string,
   *   alsScore: number,
   *   rating: number,
   *   reviewCount: number,
   *   level?: string,
   *   topics?: string[],
   *   highlight?: string,
   *   selected?: boolean,
   *   onclick?: () => void
   * }}
   */
  let {
    title,
    platform,
    duration,
    alsScore,
    rating,
    reviewCount,
    level = 'Intermediate',
    topics = [],
    highlight = '',
    selected = false,
    onclick
  } = $props();

  /** @param {number} score */
  function alsTone(score) {
    if (score >= 9) return 'badge-success';
    if (score >= 8) return 'badge-primary';
    if (score >= 7) return 'badge-warning';
    return 'badge-muted';
  }
</script>

<article
  class="course-card card-elevated group relative overflow-hidden transition-all
    {selected ? 'ring-2 ring-primary shadow-md' : ''}"
>
  <button type="button" class="w-full text-left" {onclick}>
    <div class="h-1.5 bg-gradient-to-r from-primary/80 via-primary to-primary/40"></div>

    <div class="p-5">
      <div class="mb-3 flex items-start justify-between gap-3">
        <div class="min-w-0 flex-1">
          <div class="mb-1 flex items-center gap-2 text-xs font-medium text-muted-foreground">
            <GraduationCap class="h-3.5 w-3.5 shrink-0" />
            <span class="truncate">{platform}</span>
            <span aria-hidden="true">·</span>
            <span class="inline-flex items-center gap-1">
              <Clock class="h-3 w-3" />
              {duration}
            </span>
          </div>
          <h3 class="font-display text-base font-semibold leading-snug text-foreground group-hover:text-primary transition-colors">
            {title}
          </h3>
        </div>
        <div class="shrink-0 text-center">
          <div class="rounded-xl px-2.5 py-1.5 text-sm font-bold tabular-nums {alsTone(alsScore)}">
            {alsScore.toFixed(1)}
          </div>
          <p class="mt-0.5 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">ALS</p>
        </div>
      </div>

      <div class="mb-3 flex flex-wrap items-center gap-2">
        <div class="flex items-center gap-0.5" aria-label="{rating} out of 5 stars">
          {#each Array(5) as _, i}
            <Star
              class="h-3.5 w-3.5 {i < Math.floor(rating) ? 'fill-warning text-warning' : 'text-border'}"
            />
          {/each}
          <span class="ml-1 text-xs text-muted-foreground tabular-nums">({reviewCount.toLocaleString()})</span>
        </div>
        <span class="rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide badge-muted">
          {level}
        </span>
      </div>

      {#if topics.length}
        <div class="mb-3 flex flex-wrap gap-1.5">
          {#each topics.slice(0, 4) as topic}
            <span class="rounded-md bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
              {topic}
            </span>
          {/each}
          {#if topics.length > 4}
            <span class="rounded-md bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
              +{topics.length - 4}
            </span>
          {/if}
        </div>
      {/if}

      {#if highlight}
        <blockquote class="rounded-lg border-l-2 border-primary/40 bg-muted/30 px-3 py-2 text-sm italic text-muted-foreground">
          "{highlight}"
        </blockquote>
      {/if}

      <div class="mt-4 flex items-center justify-between text-xs font-semibold text-primary opacity-0 transition-opacity group-hover:opacity-100">
        <span>View details</span>
        <ExternalLink class="h-3.5 w-3.5" />
      </div>
    </div>
  </button>
</article>
