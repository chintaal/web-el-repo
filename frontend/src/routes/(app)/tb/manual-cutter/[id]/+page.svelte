<script lang="ts">
	/**
	 * Manual Cutter — full pipeline: cut all pages → annotate Q/A regions → organize sub-decks → export.
	 */
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { cutStore, allCuts } from '$lib/tb/stores/cutStore';
	import type { Cut } from '$lib/api/types';
	import type { ManualCutterStep } from '$lib/tb/types/manual-cutter';
	import { isCutFullyAnnotated, isManualCutterCut } from '$lib/tb/types/manual-cutter';
	import { buildExportCutsFromRegions, buildPageCuts } from '$lib/tb/utils/manual-cutter-helpers';
	import type { PageData } from './$types';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Scissors from '@lucide/svelte/icons/scissors';
	import PenLine from '@lucide/svelte/icons/pen-line';
	import FolderTree from '@lucide/svelte/icons/folder-tree';
	import Download from '@lucide/svelte/icons/download';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Check from '@lucide/svelte/icons/check';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import CutAnnotator from '$lib/tb/components/manual-cutter/CutAnnotator.svelte';
	import SubDeckOrganizer from '$lib/tb/components/manual-cutter/SubDeckOrganizer.svelte';

	let { data } = $props<{ data: PageData }>();

	let bookId = $derived(data.bookId);
	let book = $state<PageData['book']>(null);
	let initialLoading = $state(true);
	let loadError = $state<string | null>(null);

	$effect(() => {
		if (data.book) {
			book = data.book;
			initialLoading = false;
		}
	});

	let step = $state<ManualCutterStep>('cut');
	let cuttingAll = $state(false);
	let applyingRegions = $state(false);
	let exporting = $state(false);
	let annotateIndex = $state(0);

	const STEPS: { id: ManualCutterStep; label: string; icon: typeof Scissors }[] = [
		{ id: 'cut', label: 'Cut Pages', icon: Scissors },
		{ id: 'annotate', label: 'Annotate Q/A', icon: PenLine },
		{ id: 'organize', label: 'Sub-Decks', icon: FolderTree },
		{ id: 'export', label: 'Export', icon: Download }
	];

	onMount(async () => {
		if (data.book) return;
		try {
			const [hydratedBook, hydratedCuts] = await Promise.all([
				apiClient.getBook(data.bookId),
				apiClient.listCuts(data.bookId)
			]);
			book = hydratedBook;
			cutStore.initFromData(data.bookId, hydratedCuts);
		} catch (e: unknown) {
			loadError = e instanceof Error ? e.message : 'Failed to load book';
			toast.error(loadError);
		} finally {
			initialLoading = false;
		}
	});

	$effect(() => {
		if (data.book) {
			cutStore.initFromData(data.bookId, data.cuts);
		}
		return () => {
			cutStore.flush().then(() => cutStore.reset());
		};
	});

	let cuts = $derived($allCuts);
	let manualCuts = $derived(cuts.filter(isManualCutterCut));
	let activeManualCuts = $derived(manualCuts.filter((c) => c.section_type !== 'exclude'));
	let annotatedCount = $derived(activeManualCuts.filter(isCutFullyAnnotated).length);

	async function cutAllPages() {
		if (!book || cuttingAll) return;
		if (cuts.length > 0) {
			if (
				!confirm(
					`This will delete all ${cuts.length} existing cuts and create ${book.total_pages} full-page cuts. Continue?`
				)
			) {
				return;
			}
			await cutStore.deleteAllCuts();
		}
		cuttingAll = true;
		try {
			const payloads = buildPageCuts(bookId, book.total_pages, 0);
			const created = await cutStore.createCutsBatch(payloads, 'manual-cutter');
			if (created.length > 0) {
				toast.success(`Created ${created.length} page cuts`);
				step = 'annotate';
			} else {
				toast.error('Failed to create cuts');
			}
		} finally {
			cuttingAll = false;
		}
	}

	function handleUpdateCut(cutId: number, updates: Partial<Cut>) {
		cutStore.updateCut(cutId, updates);
	}

	/** Convert Q/A regions to front/back rectangular cuts for Anki export. */
	async function applyRegionsForExport() {
		if (!book || applyingRegions) return;
		applyingRegions = true;
		try {
			for (const cut of activeManualCuts) {
				if (!isCutFullyAnnotated(cut)) continue;
				const { frontUpdates, backCut } = buildExportCutsFromRegions(cut, bookId);
				if (Object.keys(frontUpdates).length > 0) {
					cutStore.updateCut(cut.id, frontUpdates);
				}
				if (backCut) {
					await cutStore.createCut(backCut, 'manual-cutter');
				}
			}
			await cutStore.flush();
			toast.success('Regions applied for export');
		} catch {
			toast.error('Failed to apply regions');
		} finally {
			applyingRegions = false;
		}
	}

	async function exportDeck() {
		if (!book || exporting) return;
		exporting = true;
		try {
			await applyRegionsForExport();
			const { blob } = await apiClient.generateDeck(bookId, `${book.title} - Manual Cutter`);
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${book.title}.apkg`;
			a.click();
			URL.revokeObjectURL(url);
			toast.success('Deck downloaded');
		} catch {
			toast.error('Export failed — try from the book pipeline export step');
		} finally {
			exporting = false;
		}
	}

	async function exportZip() {
		if (!book) return;
		exporting = true;
		try {
			const blob = await apiClient.exportCutsAsZip(bookId);
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${book.title}_manual_cuts.zip`;
			a.click();
			URL.revokeObjectURL(url);
			toast.success('ZIP downloaded');
		} catch {
			toast.error('ZIP export failed');
		} finally {
			exporting = false;
		}
	}

	function stepIndex(s: ManualCutterStep): number {
		return STEPS.findIndex((x) => x.id === s);
	}

	function canAdvance(): boolean {
		if (step === 'cut') return activeManualCuts.length > 0;
		if (step === 'annotate') return annotatedCount > 0;
		if (step === 'organize') return true;
		return false;
	}

	function nextStep() {
		const idx = stepIndex(step);
		if (idx < STEPS.length - 1) {
			step = STEPS[idx + 1].id;
		}
	}
</script>

{#if initialLoading}
	<main class="flex min-h-svh items-center justify-center">
		<div class="flex flex-col items-center gap-3 text-muted-foreground">
			<Spinner class="size-8" />
			<p>Loading manual cutter…</p>
		</div>
	</main>
{:else if !book}
	<main class="flex min-h-svh items-center justify-center px-6">
		<div class="max-w-md text-center">
			<p class="text-lg font-medium">Could not load this book</p>
			<p class="mt-2 text-sm text-muted-foreground">{loadError ?? 'Book not found.'}</p>
			<Button class="mt-6" variant="outline" onclick={() => goto('/library')}>Back to library</Button>
		</div>
	</main>
{:else}
	<header class="sticky top-0 z-40 border-b bg-background/95 backdrop-blur">
		<div class="mx-auto flex max-w-5xl items-center justify-between px-6 py-3">
			<div class="flex items-center gap-3">
				<Button variant="ghost" size="sm" class="gap-1.5" onclick={() => goto(`/tb/books/${bookId}`)}>
					<ArrowLeft class="size-4" />
					Pipeline
				</Button>
				<div>
					<div class="flex items-center gap-2">
						<Badge variant="secondary">Manual Cutter</Badge>
						<h1 class="text-sm font-semibold">{book.title}</h1>
					</div>
					<p class="text-xs text-muted-foreground">{book.total_pages} pages · {activeManualCuts.length} cuts</p>
				</div>
			</div>
		</div>

		<!-- Step indicator -->
		<div class="border-t bg-muted/20 px-6 py-3">
			<div class="mx-auto flex max-w-5xl items-center gap-1">
				{#each STEPS as s, i (s.id)}
					{@const Icon = s.icon}
					{@const current = step === s.id}
					{@const done = stepIndex(step) > i}
					<button
						type="button"
						class="flex flex-1 items-center gap-2 rounded-lg px-3 py-2 text-left transition-colors {current
							? 'bg-primary/10 text-primary'
							: done
								? 'text-foreground hover:bg-muted/50'
								: 'text-muted-foreground hover:bg-muted/30'}"
						onclick={() => (step = s.id)}
					>
						<span
							class="flex size-7 shrink-0 items-center justify-center rounded-full border-2 text-xs {current
								? 'border-primary bg-primary text-primary-foreground'
								: done
									? 'border-primary bg-primary/20 text-primary'
									: 'border-border'}"
						>
							{#if done && !current}
								<Check class="size-3.5" />
							{:else}
								<Icon class="size-3.5" />
							{/if}
						</span>
						<span class="hidden text-xs font-medium sm:inline">{s.label}</span>
					</button>
					{#if i < STEPS.length - 1}
						<ChevronRight class="size-4 shrink-0 text-muted-foreground/40" />
					{/if}
				{/each}
			</div>
		</div>
	</header>

	<main class="mx-auto max-w-5xl px-6 py-8">
		{#if step === 'cut'}
			<div class="space-y-6">
				<div>
					<h2 class="text-lg font-semibold">Cut All Pages</h2>
					<p class="mt-1 text-sm text-muted-foreground">
						Create one cut per page covering the full page. Each cut becomes a card candidate for Q/A annotation.
					</p>
				</div>

				<div class="grid gap-4 sm:grid-cols-2">
					<div class="rounded-xl border bg-card p-6">
						<Scissors class="mb-3 size-8 text-primary" />
						<h3 class="font-medium">Cut Everything</h3>
						<p class="mt-1 text-sm text-muted-foreground">
							Automatically create {book.total_pages} full-page cuts — one per page.
						</p>
						<Button class="mt-4 gap-2" onclick={cutAllPages} disabled={cuttingAll}>
							{#if cuttingAll}
								<Loader2 class="size-4 animate-spin" />
							{:else}
								<Scissors class="size-4" />
							{/if}
							Cut All {book.total_pages} Pages
						</Button>
					</div>

					<div class="rounded-xl border bg-card p-6">
						<PenLine class="mb-3 size-8 text-muted-foreground" />
						<h3 class="font-medium">Custom Cuts</h3>
						<p class="mt-1 text-sm text-muted-foreground">
							Need precise horizontal sections? Use the PDF Cutter, then return here to annotate.
						</p>
						<Button
							variant="outline"
							class="mt-4"
							onclick={() => goto(`/tb/pdf-cutter/${bookId}?mode=manual-cutter`)}
						>
							Open PDF Cutter
						</Button>
					</div>
				</div>

				{#if activeManualCuts.length > 0}
					<Alert.Root>
						<Check class="size-4" />
						<Alert.Description>
							{activeManualCuts.length} manual-cutter cuts ready. Continue to annotate Q/A regions.
						</Alert.Description>
					</Alert.Root>
				{/if}
			</div>
		{:else if step === 'annotate'}
			<CutAnnotator
				cuts={manualCuts}
				{bookId}
				currentIndex={annotateIndex}
				onIndexChange={(i) => (annotateIndex = i)}
				onUpdateCut={handleUpdateCut}
			/>
		{:else if step === 'organize'}
			<SubDeckOrganizer cuts={manualCuts} bookTitle={book.title} onUpdateCut={handleUpdateCut} />
		{:else if step === 'export'}
			<div class="space-y-6">
				<div>
					<h2 class="text-lg font-semibold">Export</h2>
					<p class="mt-1 text-sm text-muted-foreground">
						Download your Anki deck or cut images. Q/A regions are converted to front/back cuts on export.
					</p>
				</div>

				<div class="grid grid-cols-3 gap-3">
					<div class="rounded-xl border px-4 py-3 text-center">
						<div class="text-2xl font-bold tabular-nums">{activeManualCuts.length}</div>
						<div class="text-xs text-muted-foreground">Cards</div>
					</div>
					<div class="rounded-xl border px-4 py-3 text-center">
						<div class="text-2xl font-bold tabular-nums text-success">{annotatedCount}</div>
						<div class="text-xs text-muted-foreground">Annotated</div>
					</div>
					<div class="rounded-xl border px-4 py-3 text-center">
						<div class="text-2xl font-bold tabular-nums">{activeManualCuts.length - annotatedCount}</div>
						<div class="text-xs text-muted-foreground">Pending</div>
					</div>
				</div>

				{#if annotatedCount < activeManualCuts.length}
					<Alert.Root>
						<AlertTriangle class="size-4" />
						<Alert.Description>
							{activeManualCuts.length - annotatedCount} cuts missing Q/A regions. Export will use full cut images for those.
						</Alert.Description>
					</Alert.Root>
				{/if}

				<div class="flex flex-wrap gap-3">
					<Button onclick={exportDeck} disabled={exporting || activeManualCuts.length === 0} class="gap-2">
						{#if exporting}
							<Loader2 class="size-4 animate-spin" />
						{:else}
							<Download class="size-4" />
						{/if}
						Download Anki Deck (.apkg)
					</Button>
					<Button variant="outline" onclick={exportZip} disabled={exporting} class="gap-2">
						<Download class="size-4" />
						Export ZIP
					</Button>
					<Button variant="outline" onclick={() => goto(`/tb/books/${bookId}?step=export`)}>
						Book Pipeline Export
					</Button>
				</div>
			</div>
		{/if}

		<!-- Step navigation -->
		<div class="mt-10 flex items-center justify-between border-t pt-6">
			<Button
				variant="outline"
				disabled={stepIndex(step) === 0}
				onclick={() => (step = STEPS[stepIndex(step) - 1].id)}
			>
				Back
			</Button>
			{#if step !== 'export'}
				<Button onclick={nextStep} disabled={!canAdvance()} class="gap-1.5">
					Continue
					<ChevronRight class="size-4" />
				</Button>
			{/if}
		</div>
	</main>
{/if}
