<script lang="ts">
	/**
	 * Pipeline Step: Split Chapters
	 *
	 * Extracts chapter-specific PDFs from the source book based on detected boundaries.
	 * Reads tree/stats from workspace store.
	 */
	import { apiClient } from '$lib/api/client';
	import {
		workspace,
		chapterList,
		processingUnitList,
		splitProcessingUnitList
	} from '$lib/tb/stores/bookWorkspace';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import EyeOff from '@lucide/svelte/icons/eye-off';

	import Scissors from '@lucide/svelte/icons/scissors';
	import Download from '@lucide/svelte/icons/download';

	interface Props {
		bookId: number;
	}
	let { bookId }: Props = $props();

	let isSplitting = $state(false);
	let isDownloadingZip = $state(false);
	let splitResult = $state<{ created: number; skipped: number } | null>(null);
	let splitError = $state('');

	let flatChapters = $derived($chapterList);
	let processingUnits = $derived($processingUnitList);
	let splitUnits = $derived($splitProcessingUnitList);
	let excludedChapterCount = $derived(flatChapters.filter(n => n.excluded).length);

	async function splitIncluded() {
		const ids = processingUnits.map((unit) => unit.root.id);
		if (ids.length === 0) return;
		isSplitting = true;
		splitError = '';
		splitResult = null;
		try {
			const r = await apiClient.splitChapters(bookId, ids);
			splitResult = { created: r.chapters_split ?? 0, skipped: 0 };
			await workspace.refresh(bookId);
		} catch (e: any) {
			splitError = e.message ?? 'Split failed';
		} finally {
			isSplitting = false;
		}
	}

	async function downloadAllZip() {
		if (isDownloadingZip || splitUnits.length === 0) return;
		isDownloadingZip = true;
		try {
			const blob = await apiClient.downloadAllChaptersZip(bookId);
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			const safeTitle = ($workspace.book?.title?.trim() || `book_${bookId}`).replace(
				/[\\/:*?"<>|]/g,
				'_'
			);
			a.download = `${safeTitle}_chapters.zip`;
			a.click();
			URL.revokeObjectURL(url);
		} catch (e: unknown) {
			splitError = e instanceof Error ? e.message : 'ZIP download failed';
		} finally {
			isDownloadingZip = false;
		}
	}
</script>

<div class="space-y-6">
	<!-- Step header -->
	<div class="flex items-start gap-4">
		<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
			<Scissors class="h-5 w-5" />
		</div>
		<div>
			<h2 class="text-lg font-semibold tracking-tight">Split Chapters</h2>
			<p class="mt-0.5 text-sm text-muted-foreground">
				Extract each chapter's pages from the book PDF into individual files.
			</p>
		</div>
	</div>

	<!-- Stats grid -->
	{#if $workspace.stats}
		<div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
			{#each [
				{ label: 'Detected nodes', value: $workspace.stats.total },
				{ label: 'Pipeline units', value: processingUnits.length },
				{ label: 'Split & ready', value: splitUnits.length },
				{ label: 'Pending units', value: processingUnits.length - splitUnits.length },
				{ label: 'Excluded', value: excludedChapterCount, muted: true },
			] as stat}
				<div class="rounded-xl border bg-card px-4 py-3 text-center {stat.muted ? 'opacity-50' : ''}">
					<div class="text-2xl font-bold tabular-nums {stat.muted ? 'text-muted-foreground' : ''}">{stat.value ?? 0}</div>
					<div class="mt-0.5 text-xs text-muted-foreground">{stat.label}</div>
				</div>
			{/each}
		</div>
	{/if}

	{#if excludedChapterCount > 0}
		<Alert.Root>
			<EyeOff class="h-4 w-4" />
			<Alert.Description>
				{excludedChapterCount} node{excludedChapterCount > 1 ? 's' : ''} excluded from the
				pipeline. Only included processing units are split.
			</Alert.Description>
		</Alert.Root>
	{/if}

	{#if splitResult}
		<Alert.Root>
			<CheckCircle2 class="h-4 w-4" />
			<Alert.Description>
				Split complete — {splitResult.created} files created, {splitResult.skipped} skipped.
			</Alert.Description>
		</Alert.Root>
	{/if}

	{#if splitError}
		<Alert.Root variant="destructive">
			<AlertTriangle class="h-4 w-4" />
			<Alert.Description>{splitError}</Alert.Description>
		</Alert.Root>
	{/if}

	<!-- Action bar -->
	<div class="flex flex-wrap items-center gap-3">
		<Button onclick={splitIncluded} disabled={isSplitting || processingUnits.length === 0} class="gap-2">
			{#if isSplitting}<Loader2 class="h-4 w-4 animate-spin" />{/if}
			Split Included Units ({processingUnits.length})
		</Button>
		{#if splitUnits.length > 0}
			<Button variant="outline" onclick={downloadAllZip} disabled={isDownloadingZip} class="gap-2">
				{#if isDownloadingZip}
					<Loader2 class="h-4 w-4 animate-spin" />
				{:else}
					<Download class="h-4 w-4" />
				{/if}
				Download ZIP ({splitUnits.length})
			</Button>
			<div class="flex-1"></div>
			<Button variant="ghost" onclick={() => workspace.setStep('cuts')} class="gap-1.5 text-muted-foreground">
				Continue to Cuts <ChevronRight class="h-4 w-4" />
			</Button>
		{/if}
	</div>
</div>
