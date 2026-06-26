<script lang="ts">
	/** Fallback shell if client-side navigation bypasses the server redirect. */
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { onMount } from 'svelte';

	onMount(() => {
		const bookId = $page.params.id;
		const pageParam = $page.url.searchParams.get('page');
		const chapterParam = $page.url.searchParams.get('chapter');
		const params = new URLSearchParams();
		if (pageParam) params.set('page', pageParam);
		if (chapterParam) params.set('chapter', chapterParam);
		const suffix = params.toString() ? `?${params}` : '';
		goto(`/tb/pdf-cutter/${bookId}${suffix}`, { replaceState: true });
	});
</script>

<p class="px-6 py-12 text-sm text-muted-foreground">Opening PDF Cutter…</p>
