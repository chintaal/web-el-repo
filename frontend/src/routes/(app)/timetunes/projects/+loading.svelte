<script lang="ts">
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
</script>

<div class="mx-auto max-w-4xl px-6 py-8 pb-20" aria-busy="true" aria-label="Loading projects">
	<div class="mb-8 flex items-start justify-between gap-4">
		<Skeleton class="h-4 w-56" />
		<Skeleton class="h-9 w-28 rounded-lg" />
	</div>
	<div class="overflow-hidden rounded-xl border border-border bg-card">
		{#each [1, 2, 3, 4] as i (i)}
			<div class="flex items-center gap-3 px-4 py-3">
				<Skeleton class="h-3 w-3 rounded-full" />
				<div class="min-w-0 flex-1 space-y-1.5">
					<Skeleton class="h-4 w-40" />
					<Skeleton class="h-3 w-56" />
				</div>
				<Skeleton class="h-5 w-16 rounded-full" />
			</div>
		{/each}
	</div>
</div>
