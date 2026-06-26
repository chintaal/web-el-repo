<script lang="ts">
	/**
	 * DeckBuilder — turn the knowledge tree into a structured Anki deck.
	 *
	 * Right-side drawer over the tree editor. The user picks how tree levels map
	 * onto Anki subdecks, which deterministic card types to generate, and the
	 * pretesting front-prompt style. A live projection (server dry-run) shows the
	 * card/subdeck counts and a sample card before drafting or downloading.
	 */
	import { get } from 'svelte/store';
	import { treeStore } from '$lib/tb/stores/treeStore';
	import { apiClient } from '$lib/api/client';
	import type { DeckPrefs, DeckPlan, DeckCardType, DeckSubdeckLevel, DeckFrontMode } from '$lib/api/types';

	let { bookId, onClose }: { bookId: number; onClose: () => void } = $props();

	const DEFAULT_PREFS: DeckPrefs = {
		card_types: ['pretesting_region', 'figure'],
		front_mode: 'heuristic',
		subdeck_level: 'chapter',
	};

	// Seed once from the tree's last-used prefs (persisted server-side as gen_prefs).
	let prefs = $state<DeckPrefs>({ ...DEFAULT_PREFS, ...(get(treeStore).tree?.gen_prefs ?? {}) });

	let plan = $state<DeckPlan | null>(null);
	let planLoading = $state(false);
	let busy = $state<'' | 'draft' | 'deck'>('');
	let message = $state('');
	let error = $state('');
	let aiBusy = $state(false);
	let aiMsg = $state('');

	const SUBDECK_LEVELS: { value: DeckSubdeckLevel; label: string; hint: string }[] = [
		{ value: 'flat', label: 'Flat', hint: 'One deck' },
		{ value: 'chapter', label: 'Chapter', hint: 'Book::Chapter' },
		{ value: 'section', label: 'Section', hint: 'Book::Chapter::Section' },
		{ value: 'full', label: 'Full', hint: 'Whole path' },
	];

	const CARD_TYPES: { value: DeckCardType; label: string; desc: string }[] = [
		{ value: 'pretesting_region', label: 'Pretesting region', desc: 'Front = recall cue · back = the large highlighted region (your core method)' },
		{ value: 'figure', label: 'Figure cards', desc: 'Front = caption cue · back = the figure image region' },
		{ value: 'heading_qa', label: 'Heading Q&A', desc: 'Front = “What is <heading>?” · back = the section opener' },
	];

	const FRONT_MODES: { value: DeckFrontMode; label: string; hint: string }[] = [
		{ value: 'heuristic', label: 'Heuristic', hint: 'Heading + first-line lead' },
		{ value: 'heading', label: 'Heading only', hint: 'Recall from the heading' },
	];

	const TYPE_LABEL: Record<string, string> = {
		pretesting_region: 'Pretesting', figure: 'Figure', heading_qa: 'Heading Q&A',
	};

	function toggleType(t: DeckCardType) {
		prefs.card_types = prefs.card_types.includes(t)
			? prefs.card_types.filter((x) => x !== t)
			: [...prefs.card_types, t];
	}

	// Debounced live projection whenever prefs change (and on open).
	let timer: ReturnType<typeof setTimeout> | null = null;
	$effect(() => {
		// track prefs so the projection refreshes on any change
		void prefs.subdeck_level; void prefs.front_mode; void prefs.card_types;
		if (timer) clearTimeout(timer);
		timer = setTimeout(refreshPlan, 350);
		return () => { if (timer) clearTimeout(timer); };
	});

	async function refreshPlan() {
		planLoading = true;
		error = '';
		try {
			plan = (await treeStore.deckPlan({ ...prefs })) ?? null;
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			planLoading = false;
		}
	}

	async function draftCards() {
		busy = 'draft'; message = ''; error = '';
		try {
			const res = await treeStore.generateDraftCuts({ ...prefs }, true);
			if (res) {
				plan = res.plan ?? plan;
				message = `Drafted ${res.created} card${res.created === 1 ? '' : 's'} (replaced ${res.replaced}).`;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busy = '';
		}
	}

	async function downloadDeck() {
		busy = 'deck'; message = ''; error = '';
		try {
			const res = await treeStore.generateDeck({ ...prefs });
			if (res) {
				const url = URL.createObjectURL(res.blob);
				const a = document.createElement('a');
				a.href = url;
				a.download = res.filename;
				a.click();
				URL.revokeObjectURL(url);
				message = `Downloaded ${res.filename}`;
			}
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			busy = '';
		}
	}

	async function genAiFronts() {
		aiBusy = true; aiMsg = ''; error = '';
		try {
			const res = await treeStore.generateAiFronts();
			if (res) {
				aiMsg = res.generated
					? `Wrote ${res.generated} AI front${res.generated === 1 ? '' : 's'}${res.model ? ` · ${res.model}` : ''}.`
					: (res.error || 'No fronts generated.');
			}
			await refreshPlan(); // sample now reflects the AI fronts
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			aiBusy = false;
		}
	}

	// CSS crop of the sample's back region from the full page image.
	function cropStyle(page?: number, bbox?: number[]): string {
		if (!page || !bbox || bbox.length !== 4) return '';
		const [x0, y0, x1, y1] = bbox;
		const bw = Math.max(0.001, x1 - x0), bh = Math.max(0.001, y1 - y0);
		const posX = bw < 1 ? (x0 / (1 - bw)) * 100 : 0;
		const posY = bh < 1 ? (y0 / (1 - bh)) * 100 : 0;
		const url = apiClient.getPageImageURL(bookId, page);
		return `background-image:url('${url}');background-size:${100 / bw}% ${100 / bh}%;background-position:${posX}% ${posY}%;background-repeat:no-repeat;`;
	}

	let canGenerate = $derived(prefs.card_types.length > 0 && (plan?.total_cards ?? 0) > 0);
</script>

<!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
<div class="absolute inset-0 z-30 flex justify-end bg-black/20" onclick={onClose}>
	<!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
	<aside
		class="flex h-full w-[400px] max-w-[92vw] flex-col border-l bg-card shadow-2xl"
		onclick={(e) => e.stopPropagation()}
	>
		<header class="flex items-center justify-between border-b px-4 py-3">
			<div>
				<h2 class="text-sm font-semibold">Deck builder</h2>
				<p class="text-xs text-muted-foreground">Tree → Anki deck · deterministic</p>
			</div>
			<button class="rounded-md border px-2 py-1 text-sm hover:bg-muted" onclick={onClose}>✕</button>
		</header>

		<div class="min-h-0 flex-1 space-y-5 overflow-y-auto px-4 py-4 text-xs">
			<!-- Subdeck level -->
			<section>
				<div class="mb-1.5 font-semibold uppercase tracking-wide text-muted-foreground">Subdecks from tree</div>
				<div class="grid grid-cols-4 gap-1">
					{#each SUBDECK_LEVELS as lvl}
						<button
							type="button"
							class="rounded-md border px-1.5 py-1.5 text-center transition {prefs.subdeck_level === lvl.value ? 'border-primary bg-primary/10 font-medium text-primary' : 'hover:bg-muted'}"
							title={lvl.hint}
							onclick={() => (prefs.subdeck_level = lvl.value)}
						>{lvl.label}</button>
					{/each}
				</div>
				<p class="mt-1 text-[11px] text-muted-foreground">
					{SUBDECK_LEVELS.find((l) => l.value === prefs.subdeck_level)?.hint}
				</p>
			</section>

			<!-- Card types -->
			<section>
				<div class="mb-1.5 font-semibold uppercase tracking-wide text-muted-foreground">Card types</div>
				<div class="space-y-1.5">
					{#each CARD_TYPES as ct}
						<!-- svelte-ignore a11y_label_has_associated_control -->
						<label class="flex cursor-pointer items-start gap-2 rounded-md border p-2 transition hover:bg-muted/50 {prefs.card_types.includes(ct.value) ? 'border-primary/50 bg-primary/5' : ''}">
							<input type="checkbox" class="mt-0.5" checked={prefs.card_types.includes(ct.value)} onchange={() => toggleType(ct.value)} />
							<span>
								<span class="font-medium text-foreground">{ct.label}</span>
								<span class="block text-[11px] text-muted-foreground">{ct.desc}</span>
							</span>
						</label>
					{/each}
				</div>
			</section>

			<!-- Front mode (only meaningful for pretesting) -->
			{#if prefs.card_types.includes('pretesting_region')}
				<section>
					<div class="mb-1.5 font-semibold uppercase tracking-wide text-muted-foreground">Pretesting front cue</div>
					<div class="grid grid-cols-2 gap-1">
						{#each FRONT_MODES as fm}
							<button
								type="button"
								class="rounded-md border px-2 py-1.5 text-center transition {prefs.front_mode === fm.value ? 'border-primary bg-primary/10 font-medium text-primary' : 'hover:bg-muted'}"
								title={fm.hint}
								onclick={() => (prefs.front_mode = fm.value)}
							>{fm.label}</button>
						{/each}
					</div>
					<p class="mt-1 text-[11px] text-muted-foreground">Used as a fallback; AI fronts (below) take precedence per block.</p>
				</section>

				<section>
					<div class="mb-1.5 font-semibold uppercase tracking-wide text-muted-foreground">AI fronts (opt-in)</div>
					<button
						type="button"
						class="w-full rounded-md border px-2 py-1.5 transition hover:bg-muted disabled:opacity-50"
						disabled={aiBusy}
						onclick={genAiFronts}
					>{aiBusy ? 'Generating…' : '✨ Generate AI pretesting fronts'}</button>
					<p class="mt-1 text-[11px] text-muted-foreground">
						Writes optimized recall cues for testable blocks via the AI provider (costs apply).
						Overrides the cue style above where generated.
					</p>
					{#if aiMsg}<p class="mt-0.5 text-[11px] text-success">{aiMsg}</p>{/if}
				</section>
			{/if}

			<!-- Projection -->
			<section>
				<div class="mb-1.5 flex items-center justify-between font-semibold uppercase tracking-wide text-muted-foreground">
					<span>Projection</span>
					{#if planLoading}<span class="text-[10px] normal-case text-muted-foreground">updating…</span>{/if}
				</div>
				{#if plan}
					<div class="rounded-md border bg-muted/20 p-2.5">
						<div class="text-base font-semibold text-foreground">
							{plan.total_cards} card{plan.total_cards === 1 ? '' : 's'}
							<span class="text-xs font-normal text-muted-foreground">across {plan.subdecks.length} subdeck{plan.subdecks.length === 1 ? '' : 's'}</span>
						</div>
						{#if Object.keys(plan.by_type).length}
							<div class="mt-1.5 flex flex-wrap gap-1">
								{#each Object.entries(plan.by_type) as [t, n]}
									<span class="rounded-full bg-background px-2 py-0.5 text-[11px] text-muted-foreground">{TYPE_LABEL[t] ?? t}: <b class="text-foreground">{n}</b></span>
								{/each}
							</div>
						{/if}
						{#if plan.subdecks.length}
							<ul class="mt-2 max-h-32 space-y-0.5 overflow-y-auto">
								{#each plan.subdecks.slice(0, 50) as sd}
									<li class="flex items-center justify-between gap-2 truncate">
										<span class="truncate text-muted-foreground">{sd.name}</span>
										<span class="shrink-0 tabular-nums text-foreground">{sd.cards}</span>
									</li>
								{/each}
							</ul>
						{/if}
					</div>
				{:else if !planLoading}
					<p class="text-muted-foreground">No projection yet.</p>
				{/if}
			</section>

			<!-- Sample card -->
			{#if plan?.sample}
				<section>
					<div class="mb-1.5 font-semibold uppercase tracking-wide text-muted-foreground">Sample card</div>
					<div class="overflow-hidden rounded-md border">
						<div class="border-b bg-warning/10 px-2.5 py-2">
							<div class="text-[10px] font-semibold uppercase tracking-wide text-warning-foreground">Front (recall cue)</div>
							<p class="mt-0.5 text-foreground">{plan.sample.front_text}</p>
						</div>
						<div class="px-2.5 py-2">
							<div class="text-[10px] font-semibold uppercase tracking-wide text-success">Back (region)</div>
							{#if plan.sample.back_page && plan.sample.back_bbox}
								<div class="mt-1 h-28 w-full rounded border bg-white" style={cropStyle(plan.sample.back_page, plan.sample.back_bbox)}></div>
							{/if}
							{#if plan.sample.back_text}
								<p class="mt-1 line-clamp-3 text-[11px] text-muted-foreground">{plan.sample.back_text}</p>
							{/if}
						</div>
					</div>
				</section>
			{/if}

			{#if error}<p class="text-destructive">{error}</p>{/if}
			{#if message}<p class="text-success">{message}</p>{/if}
		</div>

		<!-- Actions -->
		<footer class="space-y-2 border-t px-4 py-3">
			<button
				class="w-full rounded-md border px-3 py-2 text-sm font-medium transition hover:bg-muted disabled:opacity-50"
				disabled={!canGenerate || busy !== ''}
				onclick={draftCards}
			>{busy === 'draft' ? 'Drafting…' : 'Save draft cards'}</button>
			<button
				class="w-full rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground transition hover:opacity-90 disabled:opacity-50"
				disabled={!canGenerate || busy !== ''}
				onclick={downloadDeck}
			>{busy === 'deck' ? 'Building .apkg…' : 'Download Anki deck (.apkg)'}</button>
			<p class="text-center text-[11px] text-muted-foreground">Draft cards also appear in the <a class="underline" href={`/tb/books/${bookId}/pdf-cutter`}>cutter</a>.</p>
		</footer>
	</aside>
</div>
