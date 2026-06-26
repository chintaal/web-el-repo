<script lang="ts">
	/**
	 * App-shell Inspector — mounts in (app)/+layout.svelte beside the main surface.
	 * Collapsed until `inspector.show(entity)` is called from any route.
	 *
	 * Entity bodies are routed by `entity.type`. Add a case here or a thin wrapper
	 * under `$lib/layout/inspector/` when an app adopts the pattern.
	 */
	import { inspector } from '$lib/stores/inspector.svelte';
	import InspectorShell from '$lib/layout/InspectorShell.svelte';
	import InspectorEntityDetail from '$lib/layout/inspector/InspectorEntityDetail.svelte';
	import HabitDetailInspector from '$lib/layout/inspector/HabitDetailInspector.svelte';
	import TimeEntryDetailInspector from '$lib/layout/inspector/TimeEntryDetailInspector.svelte';
</script>

{#if inspector.open}
	<InspectorShell
		title={inspector.entity?.title ?? 'Inspector'}
		subtitle={inspector.entity?.subtitle}
		onClose={() => inspector.close()}
		bind:width={inspector.width}
	>
		{#if inspector.entity}
			{#if inspector.entity.type === 'habit'}
				<HabitDetailInspector entity={inspector.entity} />
			{:else if inspector.entity.type === 'time-entry'}
				<TimeEntryDetailInspector entity={inspector.entity} />
			{:else}
				<InspectorEntityDetail entity={inspector.entity} />
			{/if}
		{:else}
			<p class="text-xs text-muted-foreground">Select something to inspect.</p>
		{/if}
	</InspectorShell>
{/if}
