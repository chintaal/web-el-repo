<script lang="ts">
	/**
	 * Pipeline Step: Export to Anki
	 *
	 * Build and download .apkg deck packages from current cuts.
	 * Handles: deck name, hierarchy mode, mega-deck download, per-chapter downloads.
	 */
	import { apiClient } from '$lib/api/client';
	import {
		workspace,
		estimateCardCount,
		chapterList,
		splitProcessingUnitList,
		excludedPageSet,
		downloadChapterDeck,
		downloadMegaDeck
	} from '$lib/tb/stores/bookWorkspace';
	import { allCuts } from '$lib/tb/stores/cutStore';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { goto } from '$app/navigation';
	import Download from '@lucide/svelte/icons/download';
	import FolderArchive from '@lucide/svelte/icons/folder-archive';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import Package from '@lucide/svelte/icons/package';

	interface Props {
		bookId: number;
	}
	let { bookId }: Props = $props();

	// ── Local state ──────────────────────────────────────────────────────────
	let isExporting = $state(false);
	let exportError = $state('');
	let exportDone = $state(false);

	let isZipExporting = $state(false);
	let zipError = $state('');
	let zipDone = $state(false);

	// ── Derived ──────────────────────────────────────────────────────────────
	let flatChapters = $derived($chapterList);
	let splitUnits = $derived($splitProcessingUnitList);
	let excludedChapterCount = $derived(flatChapters.filter(n => n.excluded).length);
	let excludedPages = $derived($excludedPageSet);
	let activeCuts = $derived($allCuts.filter((c) => !excludedPages.has(c.page_number)));
	let cardCount = $derived(estimateCardCount(activeCuts));

	let splitIncludedChapters = $derived(splitUnits.map((unit) => unit.root));

	// ── Actions ──────────────────────────────────────────────────────────────
	async function generateMegaDeck() {
		isExporting = true;
		exportError = '';
		exportDone = false;
		try {
			const ids = splitIncludedChapters.map(n => n.id);
			if (ids.length === 0) {
				exportError = 'No included chapters are currently available for export';
				return;
			}
			const ok = await downloadMegaDeck(
				bookId,
				$workspace.exportConfig.hierarchyMode,
				ids,
				$workspace.exportConfig.deckName || undefined,
			);
			if (ok) exportDone = true;
			else exportError = 'Export failed';
		} catch (e: any) {
			exportError = e.message ?? 'Export failed';
		} finally {
			isExporting = false;
		}
	}

	async function exportAsZip() {
		isZipExporting = true;
		zipError = '';
		zipDone = false;
		try {
			const blob = await apiClient.exportCutsAsZip(bookId);
			const url = window.URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${$workspace.book?.title ?? 'cuts'}_cuts.zip`;
			a.click();
			window.URL.revokeObjectURL(url);
			zipDone = true;
		} catch (e: any) {
			zipError = e.message ?? 'ZIP export failed';
		} finally {
			isZipExporting = false;
		}
	}
</script>

<div class="space-y-6">
	<!-- Step header -->
	<div class="flex items-start gap-4">
		<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
			<Package class="h-5 w-5" />
		</div>
		<div>
			<h2 class="text-lg font-semibold tracking-tight">Export to Anki</h2>
			<p class="mt-0.5 text-sm text-muted-foreground">
				Generate an Anki deck package (.apkg) from your cuts.
			</p>
		</div>
	</div>

	<!-- Configuration card -->
	<Card.Root class="rounded-xl">
		<Card.Content class="space-y-5 pt-5">
			<!-- Deck name -->
			<div class="space-y-2">
				<Label for="deck-name">Deck name</Label>
				<Input
					id="deck-name"
					placeholder={$workspace.book?.title ?? 'My Book'}
					value={$workspace.exportConfig.deckName}
					oninput={(e) => workspace.setExportConfig({ deckName: (e.target as HTMLInputElement).value })}
				/>
			</div>

			<!-- Hierarchy mode -->
			<div class="space-y-2">
				<Label>Deck hierarchy</Label>
				<div class="grid grid-cols-3 gap-3">
					{#each [
						{ value: 'flat', label: 'Flat', desc: 'All cards in one deck' },
						{ value: 'by_chapter', label: 'By Chapter', desc: 'Subdeck per chapter' },
						{ value: 'by_section', label: 'By Section', desc: 'Nested chapter::section' },
					] as mode}
						<button
							class="rounded-xl border p-4 text-left transition-all {$workspace.exportConfig.hierarchyMode === mode.value
								? 'border-primary bg-primary/5 shadow-sm shadow-primary/10'
								: 'hover:bg-muted/50 hover:border-border'}"
							onclick={() => workspace.setExportConfig({ hierarchyMode: mode.value as any })}
						>
							<div class="font-medium text-sm">{mode.label}</div>
							<div class="text-xs text-muted-foreground mt-0.5">{mode.desc}</div>
						</button>
					{/each}
				</div>
			</div>
		</Card.Content>
	</Card.Root>

	<!-- Stats grid -->
	<div class="grid grid-cols-3 gap-3">
		<div class="rounded-xl border bg-card px-4 py-3 text-center">
			<div class="text-2xl font-bold tabular-nums">{cardCount}</div>
			<div class="mt-0.5 text-xs text-muted-foreground">Est. cards</div>
		</div>
		<div class="rounded-xl border bg-card px-4 py-3 text-center">
			<div class="text-2xl font-bold tabular-nums">{splitIncludedChapters.length}</div>
			<div class="mt-0.5 text-xs text-muted-foreground">Chapters</div>
		</div>
		{#if excludedChapterCount > 0}
			<div class="rounded-xl border bg-card px-4 py-3 text-center opacity-50">
				<div class="text-2xl font-bold tabular-nums text-muted-foreground">{excludedChapterCount}</div>
				<div class="mt-0.5 text-xs text-muted-foreground">Excluded</div>
			</div>
		{:else}
			<div class="rounded-xl border bg-card px-4 py-3 text-center">
				<div class="text-2xl font-bold tabular-nums">{activeCuts.length}</div>
				<div class="mt-0.5 text-xs text-muted-foreground">Total cuts</div>
			</div>
		{/if}
	</div>

	{#if exportDone}
		<Alert.Root>
			<CheckCircle2 class="h-4 w-4" />
			<Alert.Description>Deck downloaded successfully!</Alert.Description>
		</Alert.Root>
	{/if}

	{#if exportError}
		<Alert.Root variant="destructive">
			<AlertTriangle class="h-4 w-4" />
			<Alert.Description>{exportError}</Alert.Description>
		</Alert.Root>
	{/if}

	{#if zipDone}
		<Alert.Root>
			<CheckCircle2 class="h-4 w-4" />
			<Alert.Description>ZIP downloaded — all cut images are inside the archive.</Alert.Description>
		</Alert.Root>
	{/if}

	{#if zipError}
		<Alert.Root variant="destructive">
			<AlertTriangle class="h-4 w-4" />
			<Alert.Description>{zipError}</Alert.Description>
		</Alert.Root>
	{/if}

	<!-- Action bar -->
	<div class="flex flex-wrap items-center gap-3">
		<Button onclick={generateMegaDeck} disabled={isExporting || $allCuts.length === 0 || splitIncludedChapters.length === 0} class="gap-2">
			{#if isExporting}
				<Loader2 class="h-4 w-4 animate-spin" />
			{:else}
				<Package class="h-4 w-4" />
			{/if}
			Download Mega Deck (.apkg)
		</Button>
		<Button variant="outline" onclick={exportAsZip} disabled={isZipExporting || $allCuts.length === 0} class="gap-2">
			{#if isZipExporting}
				<Loader2 class="h-4 w-4 animate-spin" />
			{:else}
				<FolderArchive class="h-4 w-4" />
			{/if}
			Export as ZIP
		</Button>
		<Button variant="outline" onclick={() => goto(`/tb/manual-cutter/${bookId}`)} class="gap-2">
			Manual Cutter
		</Button>
		<Button variant="outline" onclick={() => goto(`/tb/books/${bookId}/anki-builder`)} class="gap-2">
			Full export workspace
		</Button>
		<Button variant="outline" onclick={() => goto(`/tb/ankify/${bookId}`)} class="gap-2">
			Cut editor
		</Button>
	</div>

	<!-- Per-chapter downloads -->
	{#if splitIncludedChapters.length > 0}
		<div class="space-y-2">
			<p class="text-xs font-medium text-muted-foreground uppercase tracking-wider">Per-chapter downloads</p>
			<div class="flex flex-wrap gap-2">
				{#each splitIncludedChapters.slice(0, 10) as chapter}
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadChapterDeck(bookId, chapter.id, chapter.title, $allCuts)}
						class="gap-1.5"
					>
						<Download class="h-3.5 w-3.5" />
						{chapter.title.length > 20 ? chapter.title.slice(0, 20) + '…' : chapter.title}
					</Button>
				{/each}
			</div>
		</div>
	{/if}
</div>
