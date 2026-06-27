<script lang="ts">
	/**
	 * Pipeline Step: Auto-detect Cuts
	 *
	 * Surface the dedicated visual auto-cutter from the same pipeline.
	 */
	import { goto } from '$app/navigation';
	import {
		workspace,
		chapterList,
		splitProcessingUnitList,
		excludedPageSet,
		estimateCardCount
	} from '$lib/tb/stores/bookWorkspace';
	import { allCuts } from '$lib/tb/stores/cutStore';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import Scissors from '@lucide/svelte/icons/scissors';

	interface Props {
		bookId: number;
	}
	let { bookId }: Props = $props();

	let excludedChapterCount = $derived($chapterList.filter(n => n.excluded).length);
	let splitCount = $derived($splitProcessingUnitList.length);
	let excludedPages = $derived($excludedPageSet);
	let activeCuts = $derived($allCuts.filter((c) => !excludedPages.has(c.page_number)));
	let cardCount = $derived(estimateCardCount(activeCuts));
</script>

<div class="space-y-6">
	<!-- Step header -->
	<div class="flex items-start gap-4">
		<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
			<Sparkles class="h-5 w-5" />
		</div>
		<div>
			<h2 class="text-lg font-semibold tracking-tight">Auto-detect Cuts</h2>
			<p class="mt-0.5 text-sm text-muted-foreground">
				Use AI to automatically detect questions and answers in your chapter PDFs.
				{#if excludedChapterCount > 0}
					<span class="text-destructive/70">({excludedChapterCount} excluded)</span>
				{/if}
			</p>
		</div>
	</div>

	<!-- Current state summary -->
	<div class="grid grid-cols-3 gap-3">
		<div class="rounded-xl border bg-card px-4 py-3 text-center">
			<div class="text-2xl font-bold tabular-nums">{splitCount}</div>
			<div class="mt-0.5 text-xs text-muted-foreground">Split units</div>
		</div>
		<div class="rounded-xl border bg-card px-4 py-3 text-center">
			<div class="text-2xl font-bold tabular-nums">{activeCuts.length}</div>
			<div class="mt-0.5 text-xs text-muted-foreground">Current cuts</div>
		</div>
		<div class="rounded-xl border bg-card px-4 py-3 text-center">
			<div class="text-2xl font-bold tabular-nums">{cardCount}</div>
			<div class="mt-0.5 text-xs text-muted-foreground">Est. cards</div>
		</div>
	</div>

	<!-- Featured action card -->
	<Card.Root class="rounded-xl border-primary/20 bg-primary/[0.03]">
		<Card.Content class="flex items-center gap-5 py-6 px-6">
			<div class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-primary/10">
				<Sparkles class="h-6 w-6 text-primary" />
			</div>
			<div class="flex-1">
				<h3 class="font-semibold">Visual Question Auto-Cutter</h3>
				<p class="mt-1 text-sm text-muted-foreground">
					Automatically detect cut annotations using visual AI. Works best on textbook-style PDFs with clear question/answer formatting.
				</p>
			</div>
			<Button onclick={() => goto(`/tb/books/${bookId}/auto-cutter`)} class="shrink-0 gap-2">
				<ExternalLink class="h-4 w-4" />
				Open Auto-Cutter
			</Button>
		</Card.Content>
	</Card.Root>

	<!-- Manual cutter pipeline -->
	<Card.Root class="rounded-xl border-primary/20 bg-primary/[0.02]">
		<Card.Content class="flex items-center gap-5 py-5 px-6">
			<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10">
				<Scissors class="h-5 w-5 text-primary" />
			</div>
			<div class="flex-1">
				<h3 class="text-sm font-medium">Manual Cutter Pipeline</h3>
				<p class="mt-0.5 text-xs text-muted-foreground">
					Cut all pages, annotate Q/A regions with shape tools, organize sub-decks, and export.
				</p>
			</div>
			<Button variant="default" size="sm" onclick={() => goto(`/tb/manual-cutter/${bookId}`)} class="shrink-0 gap-1.5">
				Open Manual Cutter
			</Button>
		</Card.Content>
	</Card.Root>

	<!-- Alternative: PDF cutter -->
	<Card.Root class="rounded-xl">
		<Card.Content class="flex items-center gap-5 py-5 px-6">
			<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-muted">
				<Scissors class="h-5 w-5 text-muted-foreground" />
			</div>
			<div class="flex-1">
				<h3 class="text-sm font-medium">PDF Cutter</h3>
				<p class="mt-0.5 text-xs text-muted-foreground">
					Draw horizontal cut regions directly on PDF pages for precise control.
				</p>
			</div>
			<Button variant="outline" size="sm" onclick={() => goto(`/tb/books/${bookId}/pdf-cutter?page=1`)} class="shrink-0 gap-1.5">
				Open Cutter
			</Button>
		</Card.Content>
	</Card.Root>

	<!-- Action bar -->
	<div class="flex items-center gap-3">
		<Button variant="outline" onclick={() => workspace.setStep('cuts')} class="gap-1.5">
			<ChevronLeft class="h-4 w-4" />Back to Cuts
		</Button>
		{#if $allCuts.length > 0}
			<div class="flex-1"></div>
			<Button variant="ghost" onclick={() => workspace.setStep('export')} class="gap-1.5 text-muted-foreground">
				Continue to Export <ChevronRight class="h-4 w-4" />
			</Button>
		{/if}
	</div>
</div>
