<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { areas } from '$lib/stores/library';
	import { cn } from '$lib/utils.js';
	import { a11y } from '$lib/design/motion';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import {
		Empty,
		EmptyHeader,
		EmptyMedia,
		EmptyTitle,
		EmptyDescription,
		EmptyContent
	} from '$lib/components/ui/empty/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Youtube from '@lucide/svelte/icons/youtube';
	import Timer from '@lucide/svelte/icons/timer';
	import Target from '@lucide/svelte/icons/target';
	import LineChart from '@lucide/svelte/icons/line-chart';
	import ScanText from '@lucide/svelte/icons/scan-text';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Layers from '@lucide/svelte/icons/layers';
	import { AppShell } from '$lib/components/layout';
	import type { PageData } from './$types';

	interface ModuleCard {
		id: string;
		title: string;
		description: string;
		href: string;
		icon: typeof BookOpen;
		gradient: string;
	}

	let { data }: { data: PageData } = $props();

	const modules: ModuleCard[] = [
		{
			id: 'library',
			title: 'Library',
			description: 'Organize books by area and topic, then generate Anki flashcards',
			href: '/library',
			icon: BookOpen,
			gradient: 'from-indigo-500 to-violet-600'
		},
		{
			id: 'coachpilot',
			title: 'CoachPilot',
			description: 'Ask questions and get RAG-grounded answers from your material',
			href: '/coachpilot',
			icon: Sparkles,
			gradient: 'from-indigo-500 to-violet-600'
		},
		{
			id: 'coursito',
			title: 'Coursito',
			description: 'Turn YouTube lectures into structured notes and flashcards',
			href: '/coursitoagent',
			icon: Youtube,
			gradient: 'from-rose-500 to-red-600'
		},
		{
			id: 'timetunes',
			title: 'TimeTunes',
			description: 'Track time, run pomodoros, and review where your hours go',
			href: '/timetunes',
			icon: Timer,
			gradient: 'from-amber-500 to-orange-600'
		},
		{
			id: 'habitforge',
			title: 'HabitForge',
			description: 'Build and track daily habits and streaks',
			href: '/habitforge',
			icon: Target,
			gradient: 'from-emerald-500 to-teal-600'
		},
		{
			id: 'insightbridge',
			title: 'InsightBridge',
			description: 'Surface insights and trends across your activity',
			href: '/insightbridge',
			icon: LineChart,
			gradient: 'from-sky-500 to-blue-600'
		},
		{
			id: 'zetta',
			title: 'Zetta',
			description: 'Agent chat across Library, habits, and schedule with tool-call visibility',
			href: '/zetta',
			icon: Sparkles,
			gradient: 'from-violet-500 to-purple-600'
		},
		{
			id: 'di-parser',
			title: 'Doc Parser',
			description: 'Compare document-intelligence engines and extract structure',
			href: '/di-parser',
			icon: ScanText,
			gradient: 'from-slate-500 to-slate-700'
		}
	];

	let mounted = $state(false);

	let statsLoading = $derived(!data.loaded);

	let totalTopics = $derived(
		data.areas.reduce((acc, a) => acc + (a.topics?.length ?? 0), 0)
	);
	let totalBooks = $derived(
		data.areas.reduce(
			(acc, a) => acc + (a.topics ?? []).reduce((s, t) => s + t.book_count, 0),
			0
		)
	);

	$effect(() => {
		if (data.loaded) {
			areas.set(data.areas);
		}
	});

	onMount(() => {
		mounted = true;
	});

	function moduleGridCols(): number {
		if (typeof window === 'undefined') return 1;
		if (window.matchMedia('(min-width: 1024px)').matches) return 3;
		if (window.matchMedia('(min-width: 640px)').matches) return 2;
		return 1;
	}

	function handleModuleKeydown(e: KeyboardEvent, index: number) {
		const cols = moduleGridCols();
		let next = index;
		if (e.key === 'ArrowRight') next = Math.min(index + 1, modules.length - 1);
		else if (e.key === 'ArrowLeft') next = Math.max(index - 1, 0);
		else if (e.key === 'ArrowDown') next = Math.min(index + cols, modules.length - 1);
		else if (e.key === 'ArrowUp') next = Math.max(index - cols, 0);
		else return;
		e.preventDefault();
		const grid = (e.currentTarget as HTMLElement).closest('[data-module-grid]');
		const buttons = grid?.querySelectorAll<HTMLButtonElement>('button[data-module]');
		buttons?.[next]?.focus();
	}

	function formatMinutes(min: number): string {
		const h = Math.floor(min / 60);
		const m = Math.round(min % 60);
		if (h === 0) return `${m}m`;
		return `${h}h ${m}m`;
	}
</script>

<AppShell title="Cogito Hub" description="Your unified learning workspace" animate={mounted}>
	<!-- ── Activity strip ──────────────────────────────────────────── -->
	<section class="mb-10 grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="Activity overview" aria-busy={statsLoading}>
		{#if statsLoading}
			{#each Array(4) as _, i (i)}
				<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
					<Skeleton class="mb-2 h-3.5 w-16" />
					<Skeleton class="h-7 w-12" />
				</div>
			{/each}
		{:else}
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<div class="flex items-center gap-1.5 text-[11px] text-muted-foreground">
					<Layers class="h-3.5 w-3.5" />
					<span>Areas</span>
				</div>
				<p class="mt-1.5 font-display text-xl font-bold tabular-nums text-foreground">{data.areas.length}</p>
			</div>
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<div class="flex items-center gap-1.5 text-[11px] text-muted-foreground">
					<BookOpen class="h-3.5 w-3.5" />
					<span>Books</span>
				</div>
				<p class="mt-1.5 font-display text-xl font-bold tabular-nums text-foreground">{totalBooks}</p>
				{#if data.unassignedCount > 0}
					<p class="mt-0.5 text-[11px] text-muted-foreground/70">{data.unassignedCount} unassigned</p>
				{/if}
			</div>
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<div class="flex items-center gap-1.5 text-[11px] text-muted-foreground">
					<Layers class="h-3.5 w-3.5" />
					<span>Topics</span>
				</div>
				<p class="mt-1.5 font-display text-xl font-bold tabular-nums text-foreground">{totalTopics}</p>
			</div>
			<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
				<div class="flex items-center gap-1.5 text-[11px] text-muted-foreground">
					<Timer class="h-3.5 w-3.5" />
					<span>Tracked today</span>
				</div>
				<p class="mt-1.5 font-display text-xl font-bold tabular-nums text-foreground">
					{data.todayMinutes === null ? '—' : formatMinutes(data.todayMinutes)}
				</p>
			</div>
		{/if}
	</section>

	{#if !statsLoading && totalBooks === 0}
		<section class="mb-8">
			<Empty class="border border-dashed bg-muted/20 py-8">
				<EmptyHeader>
					<EmptyMedia variant="icon">
						<BookOpen class="h-5 w-5" />
					</EmptyMedia>
					<EmptyTitle>Your library is empty</EmptyTitle>
					<EmptyDescription>
						Upload your first PDF to start building flashcards and tracking study time.
					</EmptyDescription>
				</EmptyHeader>
				<EmptyContent>
					<Button size="sm" onclick={() => goto('/library')}>Go to Library</Button>
				</EmptyContent>
			</Empty>
		</section>
	{/if}

	<!-- ── Module grid ─────────────────────────────────────────────── -->
	<section class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-label="Modules" data-module-grid>
		{#each modules as mod, i (mod.id)}
			<button
				type="button"
				data-module={mod.id}
				onclick={() => goto(mod.href)}
				onkeydown={(e) => handleModuleKeydown(e, i)}
				class={cn(
					'group relative flex w-full flex-col gap-3 overflow-hidden rounded-xl border border-border bg-card p-4 text-left',
					'shadow-[var(--shadow-xs)] transition-all duration-200',
					'hover:shadow-[var(--shadow-md)] hover:-translate-y-px hover:border-border/80',
					a11y.focusRing
				)}
			>
				<div class="flex items-start justify-between gap-2">
					<span
						class={cn(
							'inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br text-white',
							mod.gradient
						)}
					>
						<mod.icon class="h-5 w-5" />
					</span>
					<ChevronRight
						class="mt-1 h-3.5 w-3.5 shrink-0 text-muted-foreground/30 transition-all duration-200 group-hover:text-muted-foreground/60 group-hover:translate-x-0.5"
					/>
				</div>
				<div>
					<h2 class="font-display text-sm font-semibold text-foreground">{mod.title}</h2>
					<p class="mt-1 text-xs leading-relaxed text-muted-foreground">{mod.description}</p>
				</div>
			</button>
		{/each}
	</section>
</AppShell>
