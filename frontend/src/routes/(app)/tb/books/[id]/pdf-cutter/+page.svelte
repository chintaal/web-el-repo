<script lang="ts">
	/**
	 * /books/[id]/pdf-cutter — Book-scoped PDF cutter.
	 *
	 * For the full visual PDF cutter experience, this page redirects to the
	 * standalone /tb/pdf-cutter/[id] route which has the complete continuous
	 * scroll PDF viewer with interactive cut creation.
	 *
	 * The book sidebar and header are provided by the parent layout.
	 */
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import type { PageData } from './$types';

	let { data } = $props<{ data: PageData }>();

	// Redirect to standalone pdf-cutter with query params preserved
	onMount(() => {
		let url = `/tb/pdf-cutter/${data.bookId}`;
		const params = new URLSearchParams();
		if (data.startPage) params.set('page', String(data.startPage));
		if (data.chapterTitle) params.set('chapter', data.chapterTitle);
		if (params.toString()) url += `?${params}`;
		goto(url, { replaceState: true });
	});
</script>

<main class="flex items-center justify-center py-20">
	<div class="text-center text-muted-foreground">
		<p>Opening PDF Cutter...</p>
	</div>
</main>
