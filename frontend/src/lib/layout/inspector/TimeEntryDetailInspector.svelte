<script lang="ts">
	/**
	 * TimeEntryDetailInspector — stub body for TimeTunes time entries.
	 *
	 * @example
	 * ```ts
	 * inspector.show({
	 *   id: entry.id,
	 *   type: 'time-entry',
	 *   title: entry.project,
	 *   subtitle: entry.duration,
	 *   meta: { startedAt: entry.start, tags: entry.tags },
	 * });
	 * ```
	 */
	import type { InspectorEntity } from '$lib/stores/inspector.svelte';
	import InspectorEntityDetail from './InspectorEntityDetail.svelte';

	let { entity }: { entity: InspectorEntity } = $props();

	const startedAt = $derived(
		typeof entity.meta?.startedAt === 'string' ? entity.meta.startedAt : null
	);
	const tags = $derived(
		Array.isArray(entity.meta?.tags)
			? entity.meta.tags.filter((t): t is string => typeof t === 'string')
			: []
	);
</script>

<InspectorEntityDetail {entity} />

<section class="mt-6 space-y-3 border-t border-border pt-4">
	<h4 class="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
		Time entry
	</h4>
	<dl class="space-y-2 text-xs">
		{#if startedAt}
			<div class="flex justify-between gap-3">
				<dt class="text-muted-foreground">Started</dt>
				<dd class="font-medium tabular-nums">{startedAt}</dd>
			</div>
		{/if}
		{#if tags.length}
			<div>
				<dt class="mb-1 text-muted-foreground">Tags</dt>
				<dd class="flex flex-wrap gap-1">
					{#each tags as tag (tag)}
						<span class="rounded-md border border-border bg-muted/50 px-1.5 py-0.5 text-[10px]">
							{tag}
						</span>
					{/each}
				</dd>
			</div>
		{/if}
	</dl>
	<p class="text-[11px] leading-relaxed text-muted-foreground">
		Stub — wire edit duration, reassign project, and delete actions here.
	</p>
</section>
