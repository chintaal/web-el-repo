<script lang="ts">
	/** Redirect from book-scoped URL to canonical manual-cutter route. */
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { onMount } from 'svelte';

	onMount(() => {
		goto(`/tb/manual-cutter/${$page.params.id}`, { replaceState: true });
	});
</script>

<p class="px-6 py-12 text-sm text-muted-foreground">Opening Manual Cutter…</p>
