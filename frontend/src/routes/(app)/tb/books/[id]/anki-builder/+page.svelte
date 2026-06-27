<script lang="ts">
	/**
	 * /books/[id]/anki-builder — Deck creation & export page.
	 *
	 * Provides:
	 * - .apkg export with hierarchical deck naming (Area::Topic::Book::Chapter)
	 * - AnkiConnect push (when available)
	 * - Export of all currently included chapters
	 * - Hierarchy mode selection
	 */
	import {
		workspace,
		splitProcessingUnitList,
		totalCardCount,
		downloadChapterDeck,
		downloadMegaDeck
	} from '$lib/tb/stores/bookWorkspace';
	import { allCuts } from '$lib/tb/stores/cutStore';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import type { PageData } from './$types';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import Package from '@lucide/svelte/icons/package';
	import Download from '@lucide/svelte/icons/download';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import Send from '@lucide/svelte/icons/send';
	import Wifi from '@lucide/svelte/icons/wifi';
	import WifiOff from '@lucide/svelte/icons/wifi-off';
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import WorkspaceStepFrame from '$lib/tb/components/WorkspaceStepFrame.svelte';
	import { goto } from '$app/navigation';

	let { data } = $props<{ data: PageData }>();

	let isExporting = $state(false);
	let isPushing = $state(false);
	let exportError = $state('');
	let exportDone = $state(false);
	let pushDone = $state(false);
	let pushError = $state('');
	let pushResult = $state<{ decks: number; notes: number } | null>(null);
	let ankiConnected = $state<boolean | null>(null);

	let splitUnits = $derived($splitProcessingUnitList);
	let cardCount = $derived($totalCardCount);
	let effectiveSplitChapters = $derived(splitUnits.map((unit) => unit.root));

	// AnkiConnect check runs once on mount
	import { onMount } from 'svelte';
	onMount(() => { checkAnkiConnect(); });

	async function checkAnkiConnect() {
		try {
			const resp = await fetch('http://127.0.0.1:8765', {
				method: 'POST',
				body: JSON.stringify({ action: 'version', version: 6 }),
				signal: AbortSignal.timeout(3000)
			});
			const body = await resp.json();
			ankiConnected = body?.result != null;
		} catch {
			ankiConnected = false;
		}
	}

	// Effective counts based on scope
	let effectiveChapterCount = $derived(
		effectiveSplitChapters.length
	);

	async function generateMegaDeck() {
		isExporting = true;
		exportError = '';
		exportDone = false;
		try {
			const chapterIds = effectiveSplitChapters.map((chapter) => chapter.id);
			if (chapterIds.length === 0) {
				exportError = 'No included chapters are currently available for export';
				return;
			}
			const ok = await downloadMegaDeck(
				data.bookId,
				$workspace.exportConfig.hierarchyMode,
				chapterIds,
				$workspace.exportConfig.deckName || undefined
			);
			if (ok) {
				exportDone = true;
				toast.success('Deck downloaded!');
			} else {
				exportError = 'Export failed';
			}
		} catch (e: any) {
			exportError = e.message ?? 'Export failed';
		} finally {
			isExporting = false;
		}
	}

	async function pushToAnki() {
		isPushing = true;
		pushError = '';
		pushDone = false;
		pushResult = null;
		try {
			const chapterIds = effectiveSplitChapters.map((chapter) => chapter.id);
			if (chapterIds.length === 0) {
				pushError = 'No included chapters are currently available for export';
				return;
			}

			const result = await apiClient.pushMegaDeck(
				data.bookId,
				$workspace.exportConfig.hierarchyMode,
				chapterIds,
				$workspace.exportConfig.deckName || undefined
			);

			pushResult = result;
			pushDone = true;
			toast.success(`Pushed ${result.notes} notes to Anki`);
		} catch (e: any) {
			pushError = e.message ?? 'Push failed. Is Anki running with AnkiConnect?';
		} finally {
			isPushing = false;
		}
	}


</script>

<WorkspaceStepFrame
	title="Ankify & Export"
	description="Configure deck hierarchy, download .apkg packages, or push directly to Anki."
>
<main class="px-6 py-8">
	<div class="space-y-6">

		<div class="flex justify-end">
			<Button variant="outline" size="sm" onclick={() => goto(`/tb/ankify/${data.bookId}`)} class="gap-2">
				<ExternalLink class="h-3.5 w-3.5" />
				Open cut editor
			</Button>
		</div>

		<!-- Scope Control -->
		<Card.Root>
			<Card.Header class="pb-3">
				<Card.Title class="text-base">Export Scope</Card.Title>
			</Card.Header>
			<Card.Content>
				<div class="flex items-center gap-3">
					<span class="text-sm text-muted-foreground">Include:</span>
					<div class="rounded-lg border border-primary bg-primary/5 px-3 py-1.5 text-sm font-medium text-primary">
						Included chapters ({effectiveSplitChapters.length})
					</div>
				</div>
			</Card.Content>
		</Card.Root>

		<!-- Deck Configuration -->
		<Card.Root>
			<Card.Header class="pb-3">
				<Card.Title class="text-base">Deck Configuration</Card.Title>
			</Card.Header>
			<Card.Content class="space-y-4">
				<!-- Deck Name -->
				<div class="space-y-2">
					<Label for="deck-name">Deck name</Label>
					<Input
						id="deck-name"
						placeholder={$workspace.book?.title ?? 'My Book'}
						value={$workspace.exportConfig.deckName}
						oninput={(e) =>
							workspace.setExportConfig({
								deckName: (e.target as HTMLInputElement).value
							})}
					/>
					<p class="text-xs text-muted-foreground">
						Full path will be: Area :: Topic :: <strong>{$workspace.exportConfig.deckName || $workspace.book?.title}</strong> :: Chapter
					</p>
				</div>

				<!-- Hierarchy Mode -->
				<div class="space-y-2">
					<Label>Deck hierarchy</Label>
					<div class="grid grid-cols-3 gap-3">
						{#each [
							{
								value: 'flat',
								label: 'Flat',
								desc: 'All cards in one deck'
							},
							{
								value: 'by_chapter',
								label: 'By Chapter',
								desc: 'Subdeck per chapter'
							},
							{
								value: 'by_section',
								label: 'By Section',
								desc: 'Nested chapter::section'
							}
						] as mode}
							<button
								class="rounded-lg border p-3 text-left transition-colors {$workspace.exportConfig
									.hierarchyMode === mode.value
									? 'border-primary bg-primary/5'
									: 'hover:bg-muted/50'}"
								onclick={() =>
									workspace.setExportConfig({
										hierarchyMode: mode.value as any
									})}
							>
								<div class="text-sm font-medium">{mode.label}</div>
								<div class="text-xs text-muted-foreground">{mode.desc}</div>
							</button>
						{/each}
					</div>
				</div>
			</Card.Content>
		</Card.Root>

		<!-- Summary -->
		<Card.Root class="bg-muted/30">
			<Card.Content class="flex gap-8 py-4">
				<div class="text-center">
					<div class="text-2xl font-bold">{cardCount}</div>
					<div class="text-xs text-muted-foreground">Est. cards</div>
				</div>
				<div class="text-center">
					<div class="text-2xl font-bold">{effectiveChapterCount}</div>
					<div class="text-xs text-muted-foreground">Chapters</div>
				</div>
				<div class="text-center">
					<div class="text-2xl font-bold capitalize">
						{$workspace.exportConfig.hierarchyMode.replace('_', ' ')}
					</div>
					<div class="text-xs text-muted-foreground">Hierarchy</div>
				</div>
			</Card.Content>
		</Card.Root>

		<!-- Status Alerts -->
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

		{#if pushDone && pushResult}
			<Alert.Root>
				<CheckCircle2 class="h-4 w-4" />
				<Alert.Description>
					Pushed {pushResult.notes} notes across {pushResult.decks} decks to Anki!
				</Alert.Description>
			</Alert.Root>
		{/if}

		{#if pushError}
			<Alert.Root variant="destructive">
				<AlertTriangle class="h-4 w-4" />
				<Alert.Description>{pushError}</Alert.Description>
			</Alert.Root>
		{/if}

		<!-- AnkiConnect Status -->
		<Card.Root class={ankiConnected === true ? 'border-success/30 bg-success/10' : ankiConnected === false ? 'border-warning/30 bg-warning/10' : ''}>
			<Card.Content class="flex items-center gap-3 py-3">
				{#if ankiConnected === true}
					<Wifi class="h-4 w-4 text-success" />
					<span class="text-sm text-success">AnkiConnect is available — you can push directly to Anki</span>
				{:else if ankiConnected === false}
					<WifiOff class="h-4 w-4 text-warning-foreground" />
					<span class="text-sm text-warning-foreground">AnkiConnect not reachable — open Anki to enable push</span>
					<button class="ml-auto text-xs text-primary hover:underline" onclick={checkAnkiConnect}>Retry</button>
				{:else}
					<Loader2 class="h-4 w-4 animate-spin text-muted-foreground" />
					<span class="text-sm text-muted-foreground">Checking AnkiConnect...</span>
				{/if}
			</Card.Content>
		</Card.Root>

		<!-- Export Actions -->
		<div class="flex flex-wrap gap-3">
			<Button
				onclick={generateMegaDeck}
				disabled={isExporting || cardCount === 0}
				class="gap-2"
			>
				{#if isExporting}
					<Loader2 class="h-4 w-4 animate-spin" />
				{:else}
					<Package class="h-4 w-4" />
				{/if}
				Download .apkg
			</Button>

			<Button
				variant="outline"
				onclick={pushToAnki}
				disabled={isPushing || cardCount === 0 || ankiConnected !== true}
				class="gap-2"
			>
				{#if isPushing}
					<Loader2 class="h-4 w-4 animate-spin" />
				{:else}
					<Send class="h-4 w-4" />
				{/if}
				Send to Anki (AnkiConnect)
			</Button>
		</div>

		<!-- Per-chapter quick exports -->
		{#if effectiveSplitChapters.length > 0}
			<div class="space-y-2">
				<h3 class="text-sm font-semibold text-muted-foreground">Per-chapter exports</h3>
				<div class="flex flex-wrap gap-2">
					{#each effectiveSplitChapters.slice(0, 15) as chapter}
						<Button
							variant="outline"
							size="sm"
							onclick={() => downloadChapterDeck(data.bookId, chapter.id, chapter.title, $allCuts)}
							class="gap-1.5"
						>
							<Download class="h-3.5 w-3.5" />
							{chapter.title.length > 25
								? chapter.title.slice(0, 25) + '…'
								: chapter.title}
						</Button>
					{/each}
					{#if effectiveSplitChapters.length > 15}
						<span class="self-center text-xs text-muted-foreground">
							+{effectiveSplitChapters.length - 15} more
						</span>
					{/if}
				</div>
			</div>
		{/if}
	</div>
</main>
</WorkspaceStepFrame>
