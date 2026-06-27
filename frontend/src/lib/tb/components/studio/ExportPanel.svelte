<script lang="ts">
	/**
	 * ExportPanel — one dockable export sheet for the studio editor.
	 *
	 * Consolidates the old pipeline ExportStep + anki-builder page + standalone
	 * export bits: deck name, hierarchy mode, mega-deck / simple-deck download,
	 * AnkiConnect push, ZIP of cut images, and per-chapter downloads.
	 */
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import {
		workspace,
		splitProcessingUnitList,
		totalCardCount,
		downloadMegaDeck,
		downloadChapterDeck,
		type HierarchyMode
	} from '$lib/tb/stores/bookWorkspace';
	import { allCuts } from '$lib/tb/stores/cutStore';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import Package from '@lucide/svelte/icons/package';
	import Download from '@lucide/svelte/icons/download';
	import FolderArchive from '@lucide/svelte/icons/folder-archive';
	import Send from '@lucide/svelte/icons/send';
	import Wifi from '@lucide/svelte/icons/wifi';
	import WifiOff from '@lucide/svelte/icons/wifi-off';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';

	interface Props {
		bookId: number;
		open: boolean;
		onOpenChange?: (open: boolean) => void;
	}
	let { bookId, open = $bindable(), onOpenChange }: Props = $props();

	let book = $derived($workspace.book);
	let cfg = $derived($workspace.exportConfig);
	let splitChapters = $derived($splitProcessingUnitList.map((u) => u.root));
	let cardCount = $derived($totalCardCount);
	let hasCuts = $derived($allCuts.some((c) => c.section_type !== 'exclude'));

	const hierarchyModes: { value: HierarchyMode; label: string; desc: string }[] = [
		{ value: 'flat', label: 'Flat', desc: 'All cards in one deck' },
		{ value: 'by_chapter', label: 'By chapter', desc: 'Subdeck per chapter' },
		{ value: 'by_section', label: 'By section', desc: 'Nested chapter::section' }
	];

	let busy = $state<'' | 'mega' | 'simple' | 'zip' | 'push'>('');
	let message = $state<{ kind: 'ok' | 'err'; text: string } | null>(null);
	let ankiConnected = $state<boolean | null>(null);

	$effect(() => {
		if (open && ankiConnected === null) checkAnkiConnect();
	});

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

	function triggerDownload(blob: Blob, filename: string) {
		const url = window.URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = filename;
		a.click();
		window.setTimeout(() => window.URL.revokeObjectURL(url), 10_000);
	}

	async function downloadMega() {
		busy = 'mega';
		message = null;
		try {
			const ids = splitChapters.map((c) => c.id);
			if (ids.length === 0) {
				message = { kind: 'err', text: 'No included chapters available — use "Download deck" instead.' };
				return;
			}
			const ok = await downloadMegaDeck(bookId, cfg.hierarchyMode, ids, cfg.deckName || undefined);
			message = ok ? { kind: 'ok', text: 'Mega deck downloaded.' } : { kind: 'err', text: 'Export failed.' };
		} catch (e) {
			message = { kind: 'err', text: e instanceof Error ? e.message : 'Export failed.' };
		} finally {
			busy = '';
		}
	}

	async function downloadSimple() {
		if (!book) return;
		busy = 'simple';
		message = null;
		try {
			const { blob, filename } = await apiClient.generateDeck(bookId, cfg.deckName || `${book.title} - Anki Deck`);
			triggerDownload(blob, filename ?? `${book.title}.apkg`);
			message = { kind: 'ok', text: 'Deck downloaded.' };
		} catch (e) {
			message = { kind: 'err', text: e instanceof Error ? e.message : 'Export failed.' };
		} finally {
			busy = '';
		}
	}

	async function pushToAnki() {
		busy = 'push';
		message = null;
		try {
			const ids = splitChapters.map((c) => c.id);
			if (ids.length === 0) {
				message = { kind: 'err', text: 'No included chapters available to push.' };
				return;
			}
			const result = await apiClient.pushMegaDeck(bookId, cfg.hierarchyMode, ids, cfg.deckName || undefined);
			message = { kind: 'ok', text: `Pushed ${result.notes} notes into ${result.decks} deck(s).` };
			toast.success(`Pushed ${result.notes} notes to Anki`);
		} catch (e) {
			message = { kind: 'err', text: e instanceof Error ? e.message : 'Push failed. Is Anki running with AnkiConnect?' };
		} finally {
			busy = '';
		}
	}

	async function exportZip() {
		busy = 'zip';
		message = null;
		try {
			const blob = await apiClient.exportCutsAsZip(bookId);
			triggerDownload(blob, `${book?.title ?? 'cuts'}_cuts.zip`);
			message = { kind: 'ok', text: 'ZIP of cut images downloaded.' };
		} catch (e) {
			message = { kind: 'err', text: e instanceof Error ? e.message : 'ZIP export failed.' };
		} finally {
			busy = '';
		}
	}
</script>

<Dialog.Root bind:open {onOpenChange}>
	<Dialog.Content class="max-h-[88vh] max-w-lg overflow-y-auto" showCloseButton>
		<Dialog.Header>
			<Dialog.Title class="flex items-center gap-2"><Package class="size-4" />Export</Dialog.Title>
			<Dialog.Description>Build an Anki deck from your cuts, or export the raw cut images.</Dialog.Description>
		</Dialog.Header>

		<div class="space-y-5 py-2">
			<!-- Deck name -->
			<div class="space-y-2">
				<Label for="studio-deck-name">Deck name</Label>
				<Input
					id="studio-deck-name"
					placeholder={book?.title ?? 'My Book'}
					value={cfg.deckName}
					oninput={(e) => workspace.setExportConfig({ deckName: (e.target as HTMLInputElement).value })}
				/>
			</div>

			<!-- Hierarchy -->
			<div class="space-y-2">
				<Label>Deck hierarchy</Label>
				<div class="grid grid-cols-3 gap-2">
					{#each hierarchyModes as mode (mode.value)}
						<button
							class="rounded-xl border p-3 text-left transition-all {cfg.hierarchyMode === mode.value
								? 'border-primary bg-primary/5 shadow-sm'
								: 'hover:border-border hover:bg-muted/50'}"
							onclick={() => workspace.setExportConfig({ hierarchyMode: mode.value })}
						>
							<div class="text-sm font-medium">{mode.label}</div>
							<div class="mt-0.5 text-[11px] text-muted-foreground">{mode.desc}</div>
						</button>
					{/each}
				</div>
			</div>

			<!-- Stats -->
			<div class="grid grid-cols-2 gap-2">
				<div class="rounded-xl border bg-card px-4 py-3 text-center">
					<div class="text-2xl font-bold tabular-nums">{cardCount}</div>
					<div class="mt-0.5 text-xs text-muted-foreground">Est. cards</div>
				</div>
				<div class="rounded-xl border bg-card px-4 py-3 text-center">
					<div class="text-2xl font-bold tabular-nums">{splitChapters.length}</div>
					<div class="mt-0.5 text-xs text-muted-foreground">Included chapters</div>
				</div>
			</div>

			{#if message}
				<Alert.Root variant={message.kind === 'err' ? 'destructive' : undefined}>
					{#if message.kind === 'err'}<AlertTriangle class="size-4" />{:else}<CheckCircle2 class="size-4" />{/if}
					<Alert.Description>{message.text}</Alert.Description>
				</Alert.Root>
			{/if}

			<!-- Primary actions -->
			<div class="flex flex-wrap gap-2">
				<Button onclick={downloadMega} disabled={busy !== '' || splitChapters.length === 0} class="gap-2">
					{#if busy === 'mega'}<Loader2 class="size-4 animate-spin" />{:else}<Package class="size-4" />{/if}
					Mega deck
				</Button>
				<Button variant="outline" onclick={downloadSimple} disabled={busy !== '' || !hasCuts} class="gap-2">
					{#if busy === 'simple'}<Loader2 class="size-4 animate-spin" />{:else}<Download class="size-4" />{/if}
					Download deck
				</Button>
				<Button variant="outline" onclick={exportZip} disabled={busy !== '' || !hasCuts} class="gap-2">
					{#if busy === 'zip'}<Loader2 class="size-4 animate-spin" />{:else}<FolderArchive class="size-4" />{/if}
					Images (ZIP)
				</Button>
			</div>

			<!-- AnkiConnect push -->
			<div class="rounded-xl border p-3">
				<div class="mb-2 flex items-center gap-2 text-xs">
					{#if ankiConnected === null}
						<span class="text-muted-foreground">Checking AnkiConnect…</span>
					{:else if ankiConnected}
						<Wifi class="size-3.5 text-success" /><span class="text-success">AnkiConnect detected</span>
					{:else}
						<WifiOff class="size-3.5 text-muted-foreground" /><span class="text-muted-foreground"
							>Anki not detected (open Anki with AnkiConnect to push directly)</span
						>
					{/if}
				</div>
				<Button
					variant="outline"
					size="sm"
					onclick={pushToAnki}
					disabled={busy !== '' || splitChapters.length === 0 || ankiConnected === false}
					class="gap-2"
				>
					{#if busy === 'push'}<Loader2 class="size-4 animate-spin" />{:else}<Send class="size-4" />{/if}
					Push to Anki
				</Button>
			</div>

			<!-- Per-chapter downloads -->
			{#if splitChapters.length > 0}
				<div class="space-y-1.5">
					<p class="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">Per-chapter</p>
					<div class="flex max-h-32 flex-wrap gap-1.5 overflow-y-auto">
						{#each splitChapters.slice(0, 24) as chapter (chapter.id)}
							<Button
								variant="outline"
								size="sm"
								class="h-7 gap-1.5 text-xs"
								onclick={() => downloadChapterDeck(bookId, chapter.id, chapter.title, $allCuts)}
							>
								<Download class="size-3" />
								{chapter.title.length > 18 ? chapter.title.slice(0, 18) + '…' : chapter.title}
							</Button>
						{/each}
					</div>
				</div>
			{/if}
		</div>
	</Dialog.Content>
</Dialog.Root>
