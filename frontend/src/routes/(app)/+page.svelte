<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { apiClient } from '$lib/api/client';
	import type { Book } from '$lib/api/client';
	import { areas, loadAreas } from '$lib/stores/library';
	import { cn } from '$lib/utils.js';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Youtube from '@lucide/svelte/icons/youtube';
	import Timer from '@lucide/svelte/icons/timer';
	import Target from '@lucide/svelte/icons/target';
	import LineChart from '@lucide/svelte/icons/line-chart';
	import ScanText from '@lucide/svelte/icons/scan-text';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Layers from '@lucide/svelte/icons/layers';

	interface ModuleCard {
		id: string;
		title: string;
		description: string;
		href: string;
		icon: typeof BookOpen;
		gradient: string;
	}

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
			id: 'di-parser',
			title: 'Doc Parser',
			description: 'Compare document-intelligence engines and extract structure',
			href: '/di-parser',
			icon: ScanText,
			gradient: 'from-slate-500 to-slate-700'
		}
	];

	let mounted = $state(false);
	let unassignedCount = $state(0);
	let todayMinutes = $state<number | null>(null);

	let totalTopics = $derived.by(() =>
		$areas.reduce((acc, a) => acc + (a.topics?.length ?? 0), 0)
	);
	let totalBooks = $derived.by(() =>
		$areas.reduce((acc, a) => acc + (a.topics ?? []).reduce((s, t) => s + t.book_count, 0), 0)
	);

	onMount(async () => {
		mounted = true;
		await Promise.all([loadAreas(), loadUnassigned(), loadToday()]);
	});

	async function loadUnassigned() {
		try {
			const all = await apiClient.listBooks();
			unassignedCount = all.filter((b: Book) => !b.topic_id).length;
		} catch {
			/* ignore */
		}
	}

	async function loadToday() {
		try {
			const today = new Date().toISOString().slice(0, 10);
			const days = await apiClient.getTtTimeByDay({ startDate: today, endDate: today });
			todayMinutes = days.reduce((sum, d) => sum + d.total_duration_minutes, 0);
		} catch {
			todayMinutes = null;
		}
	}

	function formatMinutes(min: number): string {
		const h = Math.floor(min / 60);
		const m = Math.round(min % 60);
		if (h === 0) return `${m}m`;
		return `${h}h ${m}m`;
	}
</script>

<div class="mx-auto max-w-5xl px-6 py-10 pb-20" class:animate-in={mounted}>
	<!-- ── Header ──────────────────────────────────────────────────── -->
	<header class="mb-8">
		<h1 class="font-display text-[1.875rem] font-bold leading-tight tracking-tight text-foreground">
			Cogito Hub
		</h1>
		<p class="mt-1 text-sm text-muted-foreground">Your unified learning workspace</p>
	</header>

	<!-- ── Activity strip ──────────────────────────────────────────── -->
	<section class="mb-10 grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="Activity overview">
		<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
			<div class="flex items-center gap-1.5 text-[11px] text-muted-foreground">
				<Layers class="h-3.5 w-3.5" />
				<span>Areas</span>
			</div>
			<p class="mt-1.5 font-display text-xl font-bold tabular-nums text-foreground">{$areas.length}</p>
		</div>
		<div class="rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
			<div class="flex items-center gap-1.5 text-[11px] text-muted-foreground">
				<BookOpen class="h-3.5 w-3.5" />
				<span>Books</span>
			</div>
			<p class="mt-1.5 font-display text-xl font-bold tabular-nums text-foreground">{totalBooks}</p>
			{#if unassignedCount > 0}
				<p class="mt-0.5 text-[11px] text-muted-foreground/70">{unassignedCount} unassigned</p>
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
				{todayMinutes === null ? '—' : formatMinutes(todayMinutes)}
			</p>
		</div>
	</section>

	<!-- ── Module grid ─────────────────────────────────────────────── -->
	<section class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-label="Modules">
		{#each modules as mod (mod.id)}
			<button
				type="button"
				onclick={() => goto(mod.href)}
				class={cn(
					'group relative flex w-full flex-col gap-3 overflow-hidden rounded-xl border border-border bg-card p-4 text-left',
					'shadow-[var(--shadow-xs)] transition-all duration-200',
					'hover:shadow-[var(--shadow-md)] hover:-translate-y-px hover:border-border/80',
					'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-offset-2'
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
</div>
