<script lang="ts">
	/** Fallback shell if client-side navigation bypasses the server redirect. */
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { onMount } from 'svelte';

	onMount(() => {
		const bookId = $page.params.id;
		const suffix = $page.url.search || '';
		goto(`/tb/ankify/${bookId}${suffix}`, { replaceState: true });
	});
</script>

<p class="px-6 py-12 text-sm text-muted-foreground">Opening Ankify editor…</p>
