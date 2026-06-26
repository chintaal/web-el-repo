<script lang="ts">
	import type { Cut } from '$lib/api/types';
	import { getManualCutterMeta, mergeManualCutterMeta } from '$lib/tb/types/manual-cutter';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import FolderPlus from '@lucide/svelte/icons/folder-plus';
	import GripVertical from '@lucide/svelte/icons/grip-vertical';

	interface Props {
		cuts: Cut[];
		bookTitle: string;
		onUpdateCut: (cutId: number, updates: Partial<Cut>) => void;
	}

	let { cuts, bookTitle, onUpdateCut }: Props = $props();

	let newDeckName = $state('');
	let userAddedDecks = $state<string[]>([]);

	let activeCuts = $derived(cuts.filter((c) => c.section_type !== 'exclude'));

	let subDecks = $derived.by(() => {
		const paths = new Set<string>([bookTitle, ...userAddedDecks]);
		for (const cut of activeCuts) {
			const meta = getManualCutterMeta(cut);
			if (meta?.deck_path) paths.add(meta.deck_path);
		}
		return [...paths].sort();
	});

	function deckPathFor(cut: Cut): string {
		return getManualCutterMeta(cut)?.deck_path ?? bookTitle;
	}

	function assignDeck(cutId: number, deckPath: string) {
		const cut = activeCuts.find((c) => c.id === cutId);
		if (!cut) return;
		onUpdateCut(cutId, {
			extra_metadata: mergeManualCutterMeta(cut, { deck_path: deckPath })
		});
	}

	function addSubDeck() {
		const name = newDeckName.trim();
		if (!name) return;
		const path = `${bookTitle}::${name}`;
		if (!subDecks.includes(path)) {
			userAddedDecks = [...userAddedDecks, path];
		}
		newDeckName = '';
	}

	let deckGroups = $derived.by(() => {
		const map = new Map<string, Cut[]>();
		for (const deck of subDecks) map.set(deck, []);
		for (const cut of activeCuts) {
			const path = deckPathFor(cut);
			if (!map.has(path)) map.set(path, []);
			map.get(path)!.push(cut);
		}
		return [...map.entries()];
	});

	let draggedCutId = $state<number | null>(null);

	function handleDragStart(cutId: number) {
		draggedCutId = cutId;
	}

	function handleDrop(deckPath: string) {
		if (draggedCutId !== null) {
			assignDeck(draggedCutId, deckPath);
			draggedCutId = null;
		}
	}
</script>

<div class="space-y-4">
	<div>
		<h2 class="text-lg font-semibold">Organize Sub-Decks</h2>
		<p class="text-sm text-muted-foreground">
			Drag cards into sub-decks. Deck paths use Anki's <code class="text-xs">::</code> separator.
		</p>
	</div>

	<div class="flex gap-2">
		<div class="flex-1 space-y-1">
			<Label for="new-deck" class="text-xs">New sub-deck name</Label>
			<Input
				id="new-deck"
				placeholder="e.g. Chapter 1"
				bind:value={newDeckName}
				onkeydown={(e) => e.key === 'Enter' && addSubDeck()}
			/>
		</div>
		<Button class="mt-5 gap-1.5" variant="outline" onclick={addSubDeck} disabled={!newDeckName.trim()}>
			<FolderPlus class="size-4" />
			Add
		</Button>
	</div>

	<div class="grid gap-4 md:grid-cols-2">
		{#each deckGroups as [deckPath, deckCuts] (deckPath)}
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div
				class="rounded-xl border bg-card p-4 min-h-[120px] transition-colors {draggedCutId !== null
					? 'border-dashed border-primary/50 bg-primary/[0.02]'
					: ''}"
				ondragover={(e) => e.preventDefault()}
				ondrop={() => handleDrop(deckPath)}
			>
				<div class="mb-3 flex items-center justify-between">
					<h3 class="text-sm font-medium truncate" title={deckPath}>{deckPath}</h3>
					<span class="text-xs text-muted-foreground">{deckCuts.length} cards</span>
				</div>
				<div class="space-y-1.5">
					{#each deckCuts as cut (cut.id)}
						<div
							class="flex items-center gap-2 rounded-md border bg-background px-2 py-1.5 text-xs cursor-grab active:cursor-grabbing"
							draggable="true"
							ondragstart={() => handleDragStart(cut.id)}
						>
							<GripVertical class="size-3.5 shrink-0 text-muted-foreground" />
							<span class="text-muted-foreground">p.{cut.page_number}</span>
							<span class="truncate">Cut #{cut.section_order + 1}</span>
						</div>
					{:else}
						<p class="py-4 text-center text-xs text-muted-foreground">Drop cards here</p>
					{/each}
				</div>
			</div>
		{/each}
	</div>

	<!-- Unassigned quick assign -->
	{#if activeCuts.some((c) => !getManualCutterMeta(c)?.deck_path)}
		<div class="rounded-lg border border-dashed p-3">
			<p class="mb-2 text-xs font-medium text-muted-foreground">Quick assign unassigned cards</p>
			<div class="flex flex-wrap gap-2">
				{#each activeCuts.filter((c) => !getManualCutterMeta(c)?.deck_path) as cut (cut.id)}
					<select
						class="rounded-md border bg-background px-2 py-1 text-xs"
						onchange={(e) => assignDeck(cut.id, (e.target as HTMLSelectElement).value)}
					>
						<option value="">p.{cut.page_number} → deck…</option>
						{#each subDecks as deck (deck)}
							<option value={deck}>{deck}</option>
						{/each}
					</select>
				{/each}
			</div>
		</div>
	{/if}
</div>
