<script lang="ts">
	import TimetunesShell from '$lib/timetunes/components/TimetunesShell.svelte';

	let { children } = $props();
</script>

<TimetunesShell>
	{@render children()}
</TimetunesShell>
