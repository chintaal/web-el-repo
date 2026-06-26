<script>
  import Timer from '@lucide/svelte/icons/timer';
  import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
  import CheckCheck from '@lucide/svelte/icons/check-check';
  import AlertCircle from '@lucide/svelte/icons/alert-circle';
  import BookMarked from '@lucide/svelte/icons/book-marked';
  import BarChart3 from '@lucide/svelte/icons/bar-chart-3';
  import TrendingUp from '@lucide/svelte/icons/trending-up';
  import Quote from '@lucide/svelte/icons/quote';
  import CircleDot from '@lucide/svelte/icons/circle-dot';
  import Circle from '@lucide/svelte/icons/circle';
  import PlayCircle from '@lucide/svelte/icons/play-circle';

  /** @typedef {'pending' | 'in_progress' | 'completed'} StepStatus */
  /** @typedef {{ action?: string, timeframe?: string, priority?: string, estimatedEffort?: string, subSteps?: string[], successCriteria?: string, resources?: string[], metrics?: string[], potentialChallenges?: string[], dependencies?: number[], citationDetails?: Array<{ book_title: string }> }} ActionStep */

  /**
   * @type {{
   *   step: ActionStep,
   *   index: number,
   *   status?: StepStatus,
   *   onStatusChange?: (status: StepStatus) => void,
   *   onCitationHover?: (event: MouseEvent, details: unknown[]) => void,
   *   onCitationLeave?: () => void,
   *   onCitationMove?: (event: MouseEvent) => void
   * }}
   */
  let {
    step,
    index,
    status = 'pending',
    onStatusChange,
    onCitationHover,
    onCitationLeave,
    onCitationMove
  } = $props();

  const statusCycle = /** @type {const} */ (['pending', 'in_progress', 'completed']);

  const statusMeta = {
    pending: { label: 'Pending', badge: 'badge-muted', icon: Circle, ring: 'ring-muted' },
    in_progress: { label: 'In progress', badge: 'badge-warning', icon: PlayCircle, ring: 'ring-warning/40' },
    completed: { label: 'Completed', badge: 'badge-success', icon: CheckCircle2, ring: 'ring-success/40' }
  };

  function cycleStatus() {
    const nextIndex = (statusCycle.indexOf(status) + 1) % statusCycle.length;
    onStatusChange?.(statusCycle[nextIndex]);
  }

  /** @param {unknown} priority */
  function priorityBadge(priority) {
    const p = String(priority ?? '').toLowerCase();
    if (p === 'high' || p === '5' || p === '4') return 'badge-error';
    if (p === 'medium' || p === '3') return 'badge-warning';
    if (p === 'low' || p === '2' || p === '1') return 'badge-success';
    return 'badge-muted';
  }

  const meta = $derived(statusMeta[status]);
  const StatusIcon = $derived(meta.icon);
</script>

<article
  class="action-plan-card card-elevated overflow-hidden transition-all
    {status === 'completed' ? 'opacity-90' : ''}
    {status === 'in_progress' ? 'ring-2 ' + meta.ring : ''}"
>
  <div class="flex items-stretch">
    <!-- Status rail -->
    <button
      type="button"
      class="flex w-14 shrink-0 flex-col items-center justify-center gap-1 border-r border-border bg-muted/30 px-2 py-4 transition-colors hover:bg-muted/50"
      onclick={cycleStatus}
      aria-label="Step {index + 1} status: {meta.label}. Click to change."
    >
      <span
        class="flex h-9 w-9 items-center justify-center rounded-full text-sm font-bold transition-all
          {status === 'pending' ? 'bg-muted text-muted-foreground' : ''}
          {status === 'in_progress' ? 'bg-warning/15 text-warning-foreground' : ''}
          {status === 'completed' ? 'bg-success/15 text-success' : ''}"
      >
        {#if status === 'completed'}
          <CheckCircle2 class="h-5 w-5" />
        {:else}
          {index + 1}
        {/if}
      </span>
      <StatusIcon class="h-3.5 w-3.5 text-muted-foreground" />
      <span class="text-[9px] font-semibold uppercase tracking-wide text-muted-foreground">{meta.label}</span>
    </button>

    <div class="min-w-0 flex-1 p-5">
      <div class="mb-2 flex flex-wrap items-start justify-between gap-3">
        <h3 class="font-display text-lg font-semibold leading-snug text-foreground {status === 'completed' ? 'line-through decoration-muted-foreground/50' : ''}">
          {step.action}
        </h3>
        <button
          type="button"
          class="inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold {meta.badge}"
          onclick={cycleStatus}
        >
          <CircleDot class="h-3 w-3" />
          {meta.label}
        </button>
      </div>

      <div class="mb-4 flex flex-wrap items-center gap-2">
        {#if step.timeframe}
          <span class="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold badge-primary">
            <Timer class="h-3 w-3" />
            {step.timeframe}
          </span>
        {/if}
        {#if step.priority}
          <span class="rounded-full px-2.5 py-1 text-xs font-semibold {priorityBadge(step.priority)}">
            {String(step.priority).toUpperCase()} priority
          </span>
        {/if}
        {#if step.estimatedEffort}
          <span class="rounded-full px-2.5 py-1 text-xs font-semibold badge-muted">
            Effort: {step.estimatedEffort}
          </span>
        {/if}
      </div>

      {#if step.subSteps?.length}
        <div class="mb-4 rounded-lg border border-border bg-muted/30 p-4">
          <p class="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">
            <CheckCheck class="h-3.5 w-3.5" />
            Sub-steps ({step.subSteps.length})
          </p>
          <ol class="space-y-1.5">
            {#each step.subSteps as subStep, subIdx}
              <li class="flex items-start gap-2 text-sm text-foreground/90">
                <span class="font-semibold text-primary tabular-nums">{subIdx + 1}.</span>
                <span>{subStep}</span>
              </li>
            {/each}
          </ol>
        </div>
      {/if}

      {#if step.successCriteria}
        <div class="mb-4 rounded-lg border border-border bg-success/5 p-4">
          <p class="mb-1 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-success">
            <CheckCircle2 class="h-3.5 w-3.5" />
            Success criteria
          </p>
          <p class="text-sm leading-relaxed text-foreground/90">{step.successCriteria}</p>
        </div>
      {/if}

      <div class="grid gap-4 sm:grid-cols-2">
        {#if step.resources?.length}
          <div class="rounded-lg border border-border p-4">
            <p class="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">
              <BookMarked class="h-3.5 w-3.5" />
              Resources ({step.resources.length})
            </p>
            <ul class="space-y-1.5">
              {#each step.resources as resource}
                <li class="flex items-start gap-2 text-sm">
                  <CheckCircle2 class="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                  <span>{resource}</span>
                </li>
              {/each}
            </ul>
          </div>
        {/if}

        {#if step.metrics?.length}
          <div class="rounded-lg border border-border p-4">
            <p class="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">
              <BarChart3 class="h-3.5 w-3.5" />
              Metrics ({step.metrics.length})
            </p>
            <ul class="space-y-1.5">
              {#each step.metrics as metric}
                <li class="flex items-start gap-2 text-sm">
                  <TrendingUp class="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" />
                  <span>{metric}</span>
                </li>
              {/each}
            </ul>
          </div>
        {/if}
      </div>

      {#if step.potentialChallenges?.length}
        <div class="mt-4 rounded-lg border border-border bg-warning/5 p-4">
          <p class="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-warning-foreground">
            <AlertCircle class="h-3.5 w-3.5" />
            Potential challenges
          </p>
          <ul class="space-y-1.5">
            {#each step.potentialChallenges as challenge}
              <li class="flex items-start gap-2 text-sm">
                <AlertCircle class="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" />
                <span>{challenge}</span>
              </li>
            {/each}
          </ul>
        </div>
      {/if}

      {#if step.dependencies?.length}
        <p class="mt-4 rounded-lg border border-dashed border-border bg-muted/20 px-3 py-2 text-xs text-muted-foreground">
          Depends on steps: {step.dependencies.join(', ')}
        </p>
      {/if}

      {#if step.citationDetails?.length}
        <div class="mt-4 flex flex-wrap items-center gap-2">
          <span class="text-xs font-semibold text-muted-foreground">Sources:</span>
          <div
            class="inline-flex flex-wrap items-center gap-2"
            onmouseenter={(e) => onCitationHover?.(e, step.citationDetails)}
            onmouseleave={() => onCitationLeave?.()}
            onmousemove={(e) => onCitationMove?.(e)}
          >
            {#each step.citationDetails as citation}
              <span class="inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold badge-primary">
                <Quote class="h-3 w-3" />
                {citation.book_title}
              </span>
            {/each}
          </div>
        </div>
      {/if}
    </div>
  </div>
</article>
