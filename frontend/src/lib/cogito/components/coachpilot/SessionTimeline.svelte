<script>
  import Clock from '@lucide/svelte/icons/clock';
  import Timer from '@lucide/svelte/icons/timer';
  import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
  import Circle from '@lucide/svelte/icons/circle';
  import Sparkles from '@lucide/svelte/icons/sparkles';

  /** @type {{ timeUnits?: string, events: Array<{ time: string, title: string, description: string, duration?: string }> }} */
  let { timeUnits = '', events = [] } = $props();

  let activeIndex = $state(0);

  const progressPct = $derived(
    events.length <= 1 ? 100 : (activeIndex / (events.length - 1)) * 100
  );

  /** @param {number} index */
  function phaseStatus(index) {
    if (index < activeIndex) return 'completed';
    if (index === activeIndex) return 'current';
    return 'upcoming';
  }

  /** @param {number} index @param {number} total */
  function nodeColor(index, total) {
    const hue = 270 + (index / Math.max(1, total - 1)) * 40;
    return `oklch(0.58 0.18 ${hue})`;
  }
</script>

<div class="session-timeline space-y-6">
  {#if timeUnits}
    <div class="flex flex-wrap items-center justify-between gap-3">
      <span class="inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-semibold badge-primary">
        <Clock class="h-4 w-4" />
        {timeUnits}
      </span>
      <span class="text-sm text-muted-foreground tabular-nums">
        Phase {activeIndex + 1} of {events.length}
      </span>
    </div>
  {/if}

  <!-- Session progress rail -->
  <div class="rounded-xl border border-border bg-muted/40 p-4">
    <div class="mb-2 flex items-center justify-between text-xs font-medium text-muted-foreground">
      <span>Session start</span>
      <span class="inline-flex items-center gap-1 text-primary">
        <Sparkles class="h-3.5 w-3.5" />
        {Math.round(progressPct)}% through plan
      </span>
      <span>Goal</span>
    </div>
    <div class="relative h-2 overflow-hidden rounded-full bg-border">
      <div
        class="absolute inset-y-0 left-0 rounded-full bg-primary transition-all duration-500 ease-out"
        style="width: {progressPct}%"
      ></div>
      {#each events as event, i}
        {@const left = events.length <= 1 ? 50 : (i / (events.length - 1)) * 100}
        <button
          type="button"
          class="absolute top-1/2 z-10 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-background transition-transform hover:scale-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring
            {phaseStatus(i) === 'completed' ? 'h-3.5 w-3.5 bg-primary' : ''}
            {phaseStatus(i) === 'current' ? 'h-4 w-4 bg-primary ring-4 ring-primary/20 animate-pulse' : ''}
            {phaseStatus(i) === 'upcoming' ? 'h-3 w-3 bg-muted' : ''}"
          style="left: {left}%"
          aria-label="Go to phase {i + 1}: {event.title}"
          aria-current={phaseStatus(i) === 'current' ? 'step' : undefined}
          onclick={() => (activeIndex = i)}
        ></button>
      {/each}
    </div>
    <div class="mt-3 flex justify-between gap-2 text-[11px] text-muted-foreground">
      {#each events as event, i}
        <button
          type="button"
          class="max-w-[4.5rem] truncate text-center transition-colors hover:text-foreground
            {i === activeIndex ? 'font-semibold text-primary' : ''}"
          onclick={() => (activeIndex = i)}
        >
          {event.time}
        </button>
      {/each}
    </div>
  </div>

  <!-- Vertical progression spine -->
  <div class="relative">
    <div
      class="absolute bottom-4 left-5 top-4 w-0.5 rounded-full bg-gradient-to-b from-primary/20 via-primary to-primary/20"
      aria-hidden="true"
    ></div>

    <ol class="space-y-0">
      {#each events as event, i}
        {@const status = phaseStatus(i)}
        <li class="relative pl-14 pb-8 last:pb-0">
          <!-- Node -->
          <div
            class="absolute left-3 top-5 flex h-5 w-5 items-center justify-center rounded-full border-2 border-background shadow-sm transition-all
              {status === 'completed' ? 'bg-primary text-primary-foreground' : ''}
              {status === 'current' ? 'scale-110 bg-primary text-primary-foreground ring-4 ring-primary/25' : ''}
              {status === 'upcoming' ? 'bg-card text-muted-foreground' : ''}"
            style={status !== 'upcoming' ? `border-color: ${nodeColor(i, events.length)}` : ''}
          >
            {#if status === 'completed'}
              <CheckCircle2 class="h-3 w-3" />
            {:else if status === 'current'}
              <Circle class="h-2 w-2 fill-current" />
            {:else}
              <span class="text-[10px] font-bold tabular-nums">{i + 1}</span>
            {/if}
          </div>

          <!-- Card -->
          <button
            type="button"
            class="group w-full text-left card-elevated overflow-hidden transition-all
              {status === 'current' ? 'ring-2 ring-primary/30 shadow-md' : ''}
              {status === 'upcoming' ? 'opacity-75' : ''}"
            onclick={() => (activeIndex = i)}
          >
            <div
              class="h-1 w-full transition-opacity
                {status === 'upcoming' ? 'opacity-40' : ''}"
              style="background: linear-gradient(90deg, {nodeColor(i, events.length)}, oklch(from var(--primary) l c h / 0.3))"
            ></div>
            <div class="p-5">
              <div class="mb-3 flex flex-wrap items-center gap-2">
                <span class="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold badge-primary">
                  <Clock class="h-3 w-3" />
                  {event.time}
                </span>
                {#if status === 'current'}
                  <span class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide badge-primary">
                    Current phase
                  </span>
                {:else if status === 'completed'}
                  <span class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide badge-success">
                    Done
                  </span>
                {/if}
              </div>
              <h3 class="font-display text-lg font-semibold text-foreground group-hover:text-primary transition-colors">
                {event.title}
              </h3>
              <p class="mt-2 text-sm leading-relaxed text-muted-foreground">{event.description}</p>
              {#if event.duration}
                <p class="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Timer class="h-3.5 w-3.5" />
                  Duration: {event.duration}
                </p>
              {/if}
            </div>
          </button>
        </li>
      {/each}
    </ol>
  </div>
</div>
