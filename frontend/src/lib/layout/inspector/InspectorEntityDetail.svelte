<script lang="ts">
	/** Default inspector body — entity summary + Ask AI affordance. */
	import type { InspectorEntity } from '$lib/stores/inspector.svelte';
	import { aiSession } from '$lib/stores/aiSession.svelte';
	import { toast } from '$lib/stores/toast';
	import Sparkles from '@lucide/svelte/icons/sparkles';

	let { entity }: { entity: InspectorEntity } = $props();

	function askAI() {
		aiSession.ask(`Tell me about ${entity.title}`, entity);
		toast.info(`Asked AI about ${entity.title}`);
	}
</script>

<div class="space-y-4">
	<div class="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
		{entity.type}
	</div>

	<button
	type="button"
	class="mt-4 inline-flex h-[var(--control-h)] w-full items-center justify-center gap-1.5 rounded-[var(--radius)] bg-primary px-[var(--control-px)] text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90"
	onclick={askAI}
>
	<Sparkles class="size-4" /> Ask AI about this
	</button>
</div>
