<script lang="ts">
	/**
	 * HabitDetailInspector — stub body for HabitForge habits.
	 *
	 * @example
	 * ```ts
	 * inspector.show({
	 *   id: habit.id,
	 *   type: 'habit',
	 *   title: habit.name,
	 *   subtitle: `${habit.streak} day streak`,
	 *   meta: { frequency: habit.frequency, color: habit.color },
	 * });
	 * ```
	 */
	import type { InspectorEntity } from '$lib/stores/inspector.svelte';
	import InspectorEntityDetail from './InspectorEntityDetail.svelte';

	let { entity }: { entity: InspectorEntity } = $props();

	const frequency = $derived(
		typeof entity.meta?.frequency === 'string' ? entity.meta.frequency : 'Daily'
	);
	const streak = $derived(
		typeof entity.meta?.streak === 'number' ? entity.meta.streak : null
	);
</script>

<InspectorEntityDetail {entity} />

<section class="mt-6 space-y-3 border-t border-border pt-4">
	<h4 class="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
		Habit details
	</h4>
	<dl class="space-y-2 text-xs">
		<div class="flex justify-between gap-3">
			<dt class="text-muted-foreground">Frequency</dt>
			<dd class="font-medium">{frequency}</dd>
		</div>
		{#if streak !== null}
			<div class="flex justify-between gap-3">
				<dt class="text-muted-foreground">Streak</dt>
				<dd class="font-medium tabular-nums">{streak} days</dd>
			</div>
		{/if}
	</dl>
	<p class="text-[11px] leading-relaxed text-muted-foreground">
		Stub — wire completion history, reminders, and edit actions here.
	</p>
</section>
