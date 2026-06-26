<script lang="ts">
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
</script>

<div class="mx-auto max-w-5xl px-6 py-8 pb-20" aria-busy="true" aria-label="Loading reports">
	<div class="mb-6 flex flex-wrap items-start justify-between gap-4">
		<Skeleton class="h-4 w-64" />
		<Skeleton class="h-9 w-32 rounded-lg" />
	</div>
	<div class="mb-8 flex flex-wrap gap-2">
		{#each [1, 2, 3] as i (i)}
			<Skeleton class="h-8 w-24 rounded-lg" />
		{/each}
	</div>
	<Skeleton class="mb-8 h-28 w-full rounded-xl" />
	<div class="mb-8 grid grid-cols-1 gap-6 lg:grid-cols-2">
		<Skeleton class="h-80 rounded-xl" />
		<Skeleton class="h-80 rounded-xl" />
	</div>
	<Skeleton class="h-48 w-full rounded-xl" />
</div>
