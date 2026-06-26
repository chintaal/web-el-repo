<script lang="ts">
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
</script>

<div class="mx-auto max-w-5xl px-6 py-8 pb-20" aria-busy="true" aria-label="Loading tracker">
	<Skeleton class="mb-8 h-48 w-full rounded-xl" />
	<div class="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2">
		<Skeleton class="h-24 rounded-xl" />
		<Skeleton class="h-24 rounded-xl" />
	</div>
	<Skeleton class="mb-4 h-4 w-40" />
	<Skeleton class="h-64 w-full rounded-xl" />
</div>
