<script lang="ts">
	// (app) — the three-zone shell:
	//   left nav (TreeSidebar) · center surface · right Inspector.
	import { page } from '$app/stores';
	import * as Sidebar from '$lib/components/ui/sidebar/index.js';
	import TreeSidebar from '$lib/components/TreeSidebar.svelte';
	import Inspector from '$lib/layout/Inspector.svelte';
	import CommandPalette from '$lib/command/CommandPalette.svelte';
	import { shell } from '$lib/styles/layout';
	import { cn } from '$lib/utils.js';

	let { children, data } = $props();

	// Auto-collapse the global sidebar once when entering the book workspace
	// (which has its own BookChapterSidebar) so there aren't two sidebars
	// competing for width. Stays one click away via the existing toggle —
	// doesn't fight a manual re-open on subsequent in-workspace navigation.
	let sidebarOpen = $state(true);
	let wasInBookWorkspace = false;
	$effect(() => {
		const inBookWorkspace = $page.url.pathname.startsWith('/tb/books/');
		if (inBookWorkspace && !wasInBookWorkspace) {
			sidebarOpen = false;
		}
		wasInBookWorkspace = inBookWorkspace;
	});

	function getRouteTitle(pathname: string): string {
		if (pathname === '/') return 'Cogito Hub';
		if (pathname.startsWith('/account')) return 'Cogito Account';
		if (pathname === '/library') return 'Cogito Library';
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
		if (pathname.startsWith('/habitforge')) return 'Cogito HabitForge';
		if (pathname.startsWith('/insightbridge')) return 'Cogito InsightBridge';
		if (pathname.startsWith('/zetta')) return 'Cogito Zetta';
		if (pathname.startsWith('/cogitohub')) return 'Cogito Hub';
		return 'Cogito';
	}
</script>

<svelte:head><title>{getRouteTitle($page.url.pathname)}</title></svelte:head>

<div class="contents">
	<Sidebar.Provider bind:open={sidebarOpen}>
		<TreeSidebar areas={data.areas} />
		<Sidebar.Inset>
			<a href="#main-content" class="skip-link">Skip to content</a>
			<div class="flex min-h-svh flex-1 overflow-hidden">
				<main id="main-content" tabindex="-1" class={cn(shell.main, shell.content)}>
					{@render children()}
				</main>
				<Inspector />
			</div>
		</Sidebar.Inset>
	</Sidebar.Provider>
</div>

<CommandPalette />
