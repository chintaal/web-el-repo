<script lang="ts">
	/**
	 * /books/[id]/pdf-cutter — Book-scoped PDF cutter step in the guided pipeline.
	 */
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import WorkspaceStepFrame from '$lib/tb/components/WorkspaceStepFrame.svelte';
	import { Button } from '$lib/components/ui/button/index.js';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Scissors from '@lucide/svelte/icons/scissors';
	import type { PageData } from './$types';

	let { data } = $props<{ data: PageData }>();

	let redirecting = $state(false);

	function openCutter() {
		redirecting = true;
		let url = `/tb/pdf-cutter/${data.bookId}`;
		const params = new URLSearchParams();
		if (data.startPage) params.set('page', String(data.startPage));
		if (data.chapterTitle) params.set('chapter', data.chapterTitle);
		if (params.toString()) url += `?${params}`;
		goto(url);
	}

	onMount(() => {
		const timer = setTimeout(openCutter, 1200);
		return () => clearTimeout(timer);
	});
</script>

<WorkspaceStepFrame
	title="Manual PDF Cutter"
	description="Draw and refine cut regions on the full-page PDF viewer."
>
	<main class="flex items-center justify-center px-6 py-20">
		<div class="max-w-md space-y-4 text-center">
			<span class="inline-flex size-14 items-center justify-center rounded-2xl border border-primary/20 bg-primary/10 text-primary">
				{#if redirecting}
					<Loader2 class="size-6 animate-spin" />
				{:else}
					<Scissors class="size-6" />
				{/if}
			</span>
			<div>
				<p class="text-sm font-medium text-foreground">
					{redirecting ? 'Opening PDF Cutter…' : 'Launching visual cutter'}
				</p>
				<p class="mt-1 text-xs text-muted-foreground">
					The full scroll PDF workspace opens in the next step of your pipeline.
				</p>
			</div>
			<Button variant="outline" size="sm" onclick={openCutter} disabled={redirecting}>
				Open now
			</Button>
		</div>
	</main>
</WorkspaceStepFrame>
