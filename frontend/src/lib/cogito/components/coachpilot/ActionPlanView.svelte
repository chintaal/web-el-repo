<script>
  import ClipboardList from '@lucide/svelte/icons/clipboard-list';
  import Target from '@lucide/svelte/icons/target';
  import AlertCircle from '@lucide/svelte/icons/alert-circle';
  import Clock from '@lucide/svelte/icons/clock';
  import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
  import ActionPlanCard from './ActionPlanCard.svelte';

  /**
   * @type {{
   *   content: {
   *     goal?: string,
   *     overview?: string,
   *     timeline?: string,
   *     milestones?: Array<{ title: string, description: string, targetDate?: string }>,
   *     risks?: Array<{ risk: string, impact?: string, mitigation?: string, contingency?: string }>,
   *     steps?: Array<{ action?: string, timeframe?: string, priority?: string, estimatedEffort?: string, subSteps?: string[], successCriteria?: string, resources?: string[], metrics?: string[], potentialChallenges?: string[], dependencies?: number[], citationDetails?: Array<{ book_title: string }> }>
   *   },
   *   onCitationHover?: (event: MouseEvent, details: unknown[]) => void,
   *   onCitationLeave?: () => void,
   *   onCitationMove?: (event: MouseEvent) => void
   * }}
   */
  let { content, onCitationHover, onCitationLeave, onCitationMove } = $props();

  let statusOverrides = $state(/** @type {Record<number, 'pending' | 'in_progress' | 'completed'>} */ ({}));

  const stepCount = $derived(content.steps?.length ?? 0);

  const stepStatuses = $derived.by(() =>
    Array.from({ length: stepCount }, (_, i) => statusOverrides[i] ?? 'pending')
  );

  const completedCount = $derived(stepStatuses.filter((s) => s === 'completed').length);
  const progressPct = $derived(stepCount ? Math.round((completedCount / stepCount) * 100) : 0);

  /** @param {number} index @param {'pending' | 'in_progress' | 'completed'} next */
  function updateStepStatus(index, next) {
    statusOverrides[index] = next;
  }
</script>

<div class="action-plan-view space-y-6">
  <div class="overflow-hidden rounded-xl bg-primary text-primary-foreground shadow-md">
    <div class="p-6">
      <p class="mb-1 text-sm font-semibold uppercase tracking-wide opacity-80">Goal</p>
      <p class="font-display text-xl font-semibold leading-relaxed">{content.goal}</p>
      {#if content.overview}
        <div class="mt-4 border-t border-primary-foreground/20 pt-4">
          <p class="mb-1 text-sm font-semibold opacity-80">Overview</p>
          <p class="text-sm leading-relaxed opacity-95">{content.overview}</p>
        </div>
      {/if}
      {#if content.timeline}
        <div class="mt-4 flex items-center gap-2 text-sm font-medium">
          <Clock class="h-4 w-4" />
          Timeline: {content.timeline}
        </div>
      {/if}
    </div>
    {#if content.steps?.length}
      <div class="border-t border-primary-foreground/15 bg-black/10 px-6 py-3">
        <div class="flex items-center justify-between gap-4 text-sm">
          <span class="inline-flex items-center gap-2">
            <CheckCircle2 class="h-4 w-4" />
            {completedCount} / {content.steps.length} steps completed
          </span>
          <span class="font-semibold tabular-nums">{progressPct}%</span>
        </div>
        <div class="mt-2 h-1.5 overflow-hidden rounded-full bg-primary-foreground/20">
          <div
            class="h-full rounded-full bg-primary-foreground transition-all duration-500"
            style="width: {progressPct}%"
          ></div>
        </div>
      </div>
    {/if}
  </div>

  {#if content.milestones?.length}
    <div class="rounded-xl border border-border bg-warning/5 p-5">
      <p class="mb-4 flex items-center gap-2 font-semibold text-foreground">
        <Target class="h-5 w-5 text-warning" />
        Key milestones ({content.milestones.length})
      </p>
      <div class="grid gap-3 md:grid-cols-2">
        {#each content.milestones as milestone, i}
          <div class="card-elevated p-4">
            <div class="mb-2 flex items-center gap-2">
              <span class="flex h-6 w-6 items-center justify-center rounded-full bg-warning/15 text-xs font-bold text-warning-foreground">
                {i + 1}
              </span>
              <p class="font-semibold text-foreground">{milestone.title}</p>
            </div>
            <p class="text-sm text-muted-foreground">{milestone.description}</p>
            {#if milestone.targetDate}
              <p class="mt-2 text-xs font-semibold text-warning-foreground">Target: {milestone.targetDate}</p>
            {/if}
          </div>
        {/each}
      </div>
    </div>
  {/if}

  {#if content.risks?.length}
    <div class="rounded-xl border border-border bg-destructive/5 p-5">
      <p class="mb-4 flex items-center gap-2 font-semibold text-foreground">
        <AlertCircle class="h-5 w-5 text-destructive" />
        Risk management ({content.risks.length})
      </p>
      <div class="space-y-3">
        {#each content.risks as risk}
          <div class="card-elevated p-4">
            <div class="mb-2 flex items-start justify-between gap-3">
              <p class="flex-1 font-medium text-foreground">{risk.risk}</p>
              {#if risk.impact}
                <span class="shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold
                  {risk.impact === 'High' ? 'badge-error' : risk.impact === 'Medium' ? 'badge-warning' : 'badge-success'}">
                  {risk.impact} impact
                </span>
              {/if}
            </div>
            {#if risk.mitigation}
              <p class="text-sm text-muted-foreground"><span class="font-semibold text-foreground">Mitigation:</span> {risk.mitigation}</p>
            {/if}
            {#if risk.contingency}
              <p class="mt-1 text-sm text-muted-foreground"><span class="font-semibold text-foreground">Contingency:</span> {risk.contingency}</p>
            {/if}
          </div>
        {/each}
      </div>
    </div>
  {/if}

  {#if content.steps?.length}
    <div class="rounded-xl border border-border bg-muted/20 p-4">
      <p class="flex items-center gap-2 text-sm font-semibold text-foreground">
        <ClipboardList class="h-4 w-4 text-primary" />
        Action plan — {content.steps.length} steps
      </p>
    </div>

    <div class="space-y-4">
      {#each content.steps as step, i (i)}
        <ActionPlanCard
          {step}
          index={i}
          status={stepStatuses[i]}
          onStatusChange={(next) => updateStepStatus(i, next)}
          {onCitationHover}
          {onCitationLeave}
          {onCitationMove}
        />
      {/each}
    </div>
  {/if}
</div>
