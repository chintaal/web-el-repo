<script lang="ts">
	// (app) — the three-zone shell:
	//   left nav (TreeSidebar) · center surface · right Inspector.
	import { page } from '$app/stores';
	import * as Sidebar from '$lib/components/ui/sidebar/index.js';
	import TreeSidebar from '$lib/components/TreeSidebar.svelte';
	import Inspector from '$lib/layout/Inspector.svelte';
	import CommandPalette from '$lib/command/CommandPalette.svelte';

	let { children } = $props();

	function getRouteTitle(pathname: string): string {
		if (pathname === '/') return 'Cogito Library';
		if (pathname.startsWith('/account')) return 'Cogito Account';
		if (pathname.startsWith('/library/area/')) return 'Cogito Area';
		if (pathname.startsWith('/library/topic/')) return 'Cogito Topic';
		if (pathname.startsWith('/tb/books/')) return 'Cogito Book Workspace';
		if (pathname.startsWith('/tb/ankify/')) return 'Cogito Ankify';
		if (pathname.startsWith('/tb/auto-cutter/')) return 'Cogito Auto Cutter';
		if (pathname.startsWith('/tb/chapter-splitter/')) return 'Cogito Chapter Splitter';
		if (pathname.startsWith('/tb/pdf-cutter/')) return 'Cogito PDF Cutter';
		if (pathname.startsWith('/di-parser')) return 'Cogito Document Parser';
		if (pathname.startsWith('/coachpilot')) return 'Cogito CoachPilot';
		if (pathname.startsWith('/coursito')) return 'Cogito Coursito';
		if (pathname.startsWith('/timetunes')) return 'Cogito TimeTunes';
		if (pathname.startsWith('/cogitohub')) return 'Cogito Hub';
		return 'Cogito';
	}
</script>

<svelte:head><title>{getRouteTitle($page.url.pathname)}</title></svelte:head>

<div class="contents">
	<Sidebar.Provider>
		<TreeSidebar />
		<Sidebar.Inset>
			<div class="flex min-h-svh flex-1 overflow-hidden">
				<main class="flex flex-1 flex-col overflow-y-auto animate-in">
					{@render children()}
				</main>
				<Inspector />
			</div>
		</Sidebar.Inset>
	</Sidebar.Provider>
</div>

<CommandPalette />
