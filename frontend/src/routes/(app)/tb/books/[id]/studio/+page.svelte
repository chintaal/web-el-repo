<script lang="ts">
	/**
	 * /tb/books/[id]/studio — the unified "tb Studio" editor (Phase 1, cuts mode).
	 *
	 * Renders inside the book layout, which has already hydrated the workspace +
	 * cutStore. Will become the default /tb/books/[id] surface once it reaches
	 * parity with the old pipeline dashboard.
	 */
	import type { PageData } from './$types';
	import EditorShell from '$lib/tb/components/studio/EditorShell.svelte';

	let { data } = $props<{ data: PageData }>();
</script>

<svelte:head>
	<title>Studio · {data.book?.title ?? 'Textbook'}</title>
</svelte:head>

<EditorShell bookId={data.bookId} />
