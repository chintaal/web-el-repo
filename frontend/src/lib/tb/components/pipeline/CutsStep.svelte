<script lang="ts">
	/**
	 * Pipeline Step: Manage Cuts
	 *
	 * View / edit / cycle cut annotations organized by chapter.
	 * Handles: cut grouping by chapter, inline editing, type cycling, deletion.
	 */
	import { goto } from '$app/navigation';
	import { apiClient } from '$lib/api/client';
	import type { Cut } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { workspace, estimateCardCount, chapterList, excludedPageSet, downloadChapterDeck } from '$lib/tb/stores/bookWorkspace';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Zap from '@lucide/svelte/icons/zap';
	import Layers from '@lucide/svelte/icons/layers';
	import Download from '@lucide/svelte/icons/download';
	import FolderArchive from '@lucide/svelte/icons/folder-archive';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import Pencil from '@lucide/svelte/icons/pencil';
	import X from '@lucide/svelte/icons/x';
	import Eye from '@lucide/svelte/icons/eye';
	import EyeOff from '@lucide/svelte/icons/eye-off';

	interface Props {
		bookId: number;
	}
	let { bookId }: Props = $props();

	// ── Derived state ────────────────────────────────────────────────────────
	let excludedPages = $derived($excludedPageSet);
	let activeCuts = $derived($workspace.cuts.filter((c) => !excludedPages.has(c.page_number)));
	let frontCuts = $derived(activeCuts.filter((c) => c.section_type === 'front').length);
	let backCuts = $derived(activeCuts.filter((c) => c.section_type === 'back').length);
	let excludedCuts = $derived(activeCuts.filter((c) => c.section_type === 'exclude').length);
	let cardCount = $derived(estimateCardCount(activeCuts));
	let excludedChapterCutCount = $derived($workspace.cuts.length - activeCuts.length);

	let expandedCutsChapters = $state<Set<string>>(new Set());

	let cutsByChapter = $derived.by(() => {
		const flat = $chapterList;
		const chaptersDescLevel = [...flat].sort((a, b) => b.level - a.level);
		const groups: { chapter: (typeof flat)[0] | null; cuts: Cut[]; label: string; isExcluded: boolean }[] = [];
		const assigned = new Set<number>();

		for (const chapter of chaptersDescLevel) {
			const chapterCuts = $workspace.cuts.filter(
				(c) => !assigned.has(c.id) && c.page_number >= chapter.start_page && c.page_number <= chapter.end_page
			);
			if (chapterCuts.length > 0 || chapter.excluded) {
				const sorted = [...chapterCuts].sort((a, b) => a.section_order - b.section_order);
				for (const c of sorted) assigned.add(c.id);
				groups.push({ chapter, cuts: sorted, label: chapter.title, isExcluded: chapter.excluded });
			}
		}

		const ungrouped = $workspace.cuts.filter((c) => !assigned.has(c.id));
		if (ungrouped.length > 0) {
			groups.push({ chapter: null, cuts: ungrouped.sort((a, b) => a.section_order - b.section_order), label: 'Ungrouped', isExcluded: false });
		}

		groups.sort((a, b) => {
			const aPage = a.cuts[0]?.page_number ?? a.chapter?.start_page ?? 0;
			const bPage = b.cuts[0]?.page_number ?? b.chapter?.start_page ?? 0;
			return aPage - bPage;
		});
		return groups;
	});

	// ── Cut editing ──────────────────────────────────────────────────────────
	let editingCutId = $state<number | null>(null);
	let editForm = $state<{ section_type: string; front_text: string; back_text: string; tags: string }>({
		section_type: 'front', front_text: '', back_text: '', tags: ''
	});
	let editSaving = $state(false);
	let previewCutId = $state<number | null>(null);

	function startEditCut(cut: Cut) {
		editingCutId = cut.id;
		editForm = { section_type: cut.section_type, front_text: cut.front_text ?? '', back_text: cut.back_text ?? '', tags: cut.tags ?? '' };
	}

	function cancelEditCut() { editingCutId = null; }

	async function saveEditCut(cutId: number) {
		editSaving = true;
		try {
			const updates: Partial<Cut> = {
				section_type: editForm.section_type as Cut['section_type'],
				front_text: editForm.front_text || undefined,
				back_text: editForm.back_text || undefined,
				tags: editForm.tags || undefined
			};
			await apiClient.updateCut(cutId, updates);
			workspace.updateCutLocally(cutId, updates);
			editingCutId = null;
			toast.success('Cut updated');
		} catch { toast.error('Failed to save cut'); }
		finally { editSaving = false; }
	}

	// ── Actions ──────────────────────────────────────────────────────────────
	function toggleCutsChapter(label: string) {
		const next = new Set(expandedCutsChapters);
		if (next.has(label)) next.delete(label); else next.add(label);
		expandedCutsChapters = next;
	}

	async function cycleCutType(cut: Cut) {
		const order: Array<'front' | 'back' | 'exclude'> = ['front', 'back', 'exclude'];
		const idx = order.indexOf(cut.section_type);
		const next = order[(idx + 1) % 3];
		try {
			await apiClient.updateCut(cut.id, { section_type: next });
			workspace.updateCutLocally(cut.id, { section_type: next });
		} catch { toast.error('Failed to update cut type'); }
	}

	async function handleDeleteCut(cutId: number) {
		try {
			await apiClient.deleteCut(cutId);
			workspace.removeCutLocally(cutId);
		} catch { toast.error('Failed to delete cut'); }
	}

	let clearConfirmOpen = $state(false);
	async function clearAllCuts() {
		try {
			await apiClient.deleteAllCuts(bookId);
			await workspace.refresh(bookId);
			clearConfirmOpen = false;
			toast.success('All cuts cleared');
		} catch { toast.error('Failed to clear cuts'); }
	}

	// Section-type badge color helper
	function typeBadgeClass(type: string): string {
		if (type === 'front') return 'bg-success/15 text-success hover:bg-success/25';
		if (type === 'back') return 'bg-primary/15 text-primary hover:bg-primary/25';
		return 'bg-muted text-muted-foreground hover:bg-muted/80';
	}

	let isZipExporting = $state(false);

	async function exportAsZip() {
		isZipExporting = true;
		try {
			const blob = await apiClient.exportCutsAsZip(bookId);
			const url = window.URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${$workspace.book?.title ?? 'cuts'}_cuts.zip`;
			a.click();
			window.URL.revokeObjectURL(url);
			toast.success('ZIP downloaded');
		} catch {
			toast.error('Failed to export ZIP');
		} finally {
			isZipExporting = false;
		}
	}
</script>

<div class="space-y-6">
	<!-- Step header -->
	<div class="flex items-start gap-4">
		<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
			<Layers class="h-5 w-5" />
		</div>
		<div class="min-w-0 flex-1">
			<h2 class="text-lg font-semibold tracking-tight">Manage Cuts</h2>
			<p class="mt-0.5 text-sm text-muted-foreground">
				View and edit cut annotations by chapter. Click a type badge to cycle front → back → exclude.
			</p>
		</div>
		{#if $workspace.cuts.length > 0}
			<Button variant="outline" size="sm" class="shrink-0 text-destructive" onclick={() => clearConfirmOpen = true}>
				Clear All
			</Button>
		{/if}
	</div>

	<!-- Stats grid -->
	<div class="grid grid-cols-4 gap-3">
		{#each [
			{ label: 'Est. cards', value: cardCount },
			{ label: 'Front (Q)', value: frontCuts, color: 'text-success' },
			{ label: 'Back (A)', value: backCuts, color: 'text-primary' },
			{ label: excludedCuts > 0 ? 'Excluded' : (excludedChapterCutCount > 0 ? 'In excl. chapters' : 'Total cuts'), value: excludedCuts > 0 ? excludedCuts : (excludedChapterCutCount > 0 ? excludedChapterCutCount : activeCuts.length), muted: excludedCuts > 0 || excludedChapterCutCount > 0 },
		] as stat}
			<div class="rounded-xl border bg-card px-4 py-3 text-center {stat.muted ? 'opacity-50' : ''}">
				<div class="text-2xl font-bold tabular-nums {stat.color ?? ''}">{stat.value}</div>
				<div class="mt-0.5 text-xs text-muted-foreground">{stat.label}</div>
			</div>
		{/each}
	</div>

	<!-- Quick actions -->
	<div class="flex items-center gap-2">
		<Button variant="outline" size="sm" onclick={() => goto(`/tb/books/${bookId}/auto-cutter`)} class="gap-1.5">
			<Zap class="h-3.5 w-3.5" />Auto-Cutter
		</Button>
		<Button variant="outline" size="sm" onclick={() => goto(`/tb/manual-cutter/${bookId}`)} class="gap-1.5">
			<Scissors class="h-3.5 w-3.5" />Manual Cutter
		</Button>
		<Button variant="outline" size="sm" onclick={() => goto(`/tb/books/${bookId}/pdf-cutter?page=1`)} class="gap-1.5">
			<Scissors class="h-3.5 w-3.5" />PDF Cutter
		</Button>
		{#if $workspace.cuts.length > 0}
			<Button variant="outline" size="sm" onclick={exportAsZip} disabled={isZipExporting} class="gap-1.5 ml-auto">
				{#if isZipExporting}
					<Loader2 class="h-3.5 w-3.5 animate-spin" />
				{:else}
					<FolderArchive class="h-3.5 w-3.5" />
				{/if}
				Export ZIP
			</Button>
		{/if}
	</div>

	{#if $workspace.cuts.length === 0}
		<Alert.Root>
			<AlertTriangle class="h-4 w-4" />
			<Alert.Description>
				No cuts yet. Use the <button class="text-primary underline" onclick={() => goto(`/tb/books/${bookId}/auto-cutter`)}>Auto-Cutter</button>, the <button class="text-primary underline" onclick={() => goto(`/tb/manual-cutter/${bookId}`)}>Manual Cutter</button> pipeline (cut all → annotate Q/A → export), or the <button class="text-primary underline" onclick={() => goto(`/tb/books/${bookId}/pdf-cutter?page=1`)}>PDF Cutter</button> for precise section selection.
			</Alert.Description>
		</Alert.Root>
	{/if}

	<!-- Cuts by chapter -->
	{#if cutsByChapter.length > 0}
		<div class="space-y-3">
			{#each cutsByChapter as group (group.label)}
				{#if group.isExcluded}
					<div class="flex items-center gap-3 px-4 py-2 opacity-50">
						<div class="h-px flex-1 bg-border"></div>
						<div class="flex items-center gap-1.5">
							<EyeOff class="h-3.5 w-3.5 text-destructive/60" />
							<span class="text-xs font-medium text-muted-foreground">{group.label}</span>
							<span class="rounded border border-destructive/25 bg-destructive/10 px-1.5 py-0.5 text-[9px] font-semibold text-destructive/70">EXCLUDED</span>
							{#if group.chapter}
								<span class="text-[10px] text-muted-foreground/60">pp. {group.chapter.start_page}–{group.chapter.end_page}</span>
							{/if}
							{#if group.cuts.length > 0}
								<span class="text-[10px] text-muted-foreground/60">· {group.cuts.length} cuts hidden</span>
							{/if}
						</div>
						<div class="h-px flex-1 bg-border"></div>
					</div>
				{:else}
				<Card.Root class="overflow-hidden rounded-xl">
					<button
						class="flex w-full items-center gap-3 px-5 py-3.5 hover:bg-muted/30 transition-colors text-left"
						onclick={() => toggleCutsChapter(group.label)}
					>
						<ChevronRight class="h-4 w-4 shrink-0 transition-transform {expandedCutsChapters.has(group.label) ? 'rotate-90' : ''}" />
						<div class="min-w-0 flex-1">
							<p class="truncate font-medium text-sm">{group.label}</p>
							<p class="text-xs text-muted-foreground">
								{group.cuts.length} cuts ·
								<span class="text-success">{group.cuts.filter((c) => c.section_type === 'front').length}F</span> /
								<span class="text-primary">{group.cuts.filter((c) => c.section_type === 'back').length}B</span>
								{#if group.chapter} · Pages {group.chapter.start_page}–{group.chapter.end_page}{/if}
							</p>
						</div>
						<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
						<!-- svelte-ignore a11y_click_events_have_key_events -->
						<div class="flex gap-1.5" onclick={(e) => e.stopPropagation()} role="group">
							{#if group.chapter}
								<Button size="sm" variant="ghost" onclick={() => goto(`/tb/books/${bookId}/pdf-cutter?page=${group.chapter?.start_page}&chapter=${encodeURIComponent(group.chapter?.title ?? '')}`)}>
									<Scissors class="h-3.5 w-3.5" />
								</Button>
								<Button size="sm" variant="ghost" onclick={() => group.chapter && downloadChapterDeck(bookId, group.chapter.id, group.chapter.title, $workspace.cuts)}>
									<Download class="h-3.5 w-3.5" />
								</Button>
							{/if}
						</div>
					</button>

					{#if expandedCutsChapters.has(group.label)}
						<div class="border-t divide-y divide-border">
							{#each group.cuts as cut (cut.id)}
								{#if editingCutId === cut.id}
									<!-- Inline edit form -->
									<div class="px-4 py-3 bg-muted/20 space-y-3">
										<div class="flex items-center gap-2">
											<span class="text-xs font-medium text-muted-foreground">Cut #{cut.id} · p.{cut.page_number}</span>
											<div class="ml-auto flex gap-1.5">
												<button class="rounded px-2 py-1 text-xs font-medium bg-primary text-primary-foreground hover:bg-primary/90 disabled:opacity-50" onclick={() => saveEditCut(cut.id)} disabled={editSaving}>
													{#if editSaving}<Loader2 class="inline h-3 w-3 animate-spin mr-1" />{/if}Save
												</button>
												<button class="rounded px-2 py-1 text-xs text-muted-foreground hover:bg-muted" onclick={cancelEditCut}>Cancel</button>
											</div>
										</div>
										<div class="flex gap-2">
											{#each ['front', 'back', 'exclude'] as t}
												<button
													class="rounded px-3 py-1 text-xs font-medium transition-colors {editForm.section_type === t ? typeBadgeClass(t) : 'bg-muted hover:bg-muted/80 text-muted-foreground'}"
													onclick={() => (editForm.section_type = t)}
												>{t}</button>
											{/each}
										</div>
										<div class="grid grid-cols-2 gap-3">
											<div>
												<label class="text-[10px] font-medium text-muted-foreground uppercase">Question text</label>
												<textarea class="mt-1 w-full rounded-md border bg-background px-2 py-1.5 text-xs resize-none focus:outline-none focus:ring-1 focus:ring-primary" rows="2" placeholder="Optional question text..." bind:value={editForm.front_text}></textarea>
											</div>
											<div>
												<label class="text-[10px] font-medium text-muted-foreground uppercase">Answer text</label>
												<textarea class="mt-1 w-full rounded-md border bg-background px-2 py-1.5 text-xs resize-none focus:outline-none focus:ring-1 focus:ring-primary" rows="2" placeholder="Optional answer text..." bind:value={editForm.back_text}></textarea>
											</div>
										</div>
										<div>
											<label class="text-[10px] font-medium text-muted-foreground uppercase">Tags</label>
											<input type="text" class="mt-1 w-full rounded-md border bg-background px-2 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-primary" placeholder="comma-separated tags..." bind:value={editForm.tags} />
										</div>
										{#if previewCutId === cut.id}
											<div class="rounded-lg border bg-white overflow-hidden">
												<img src={apiClient.getCutImageURL(bookId, cut.id)} alt="Cut preview" class="max-h-48 w-full object-contain" loading="lazy" />
											</div>
										{:else}
											<button class="text-xs text-primary hover:underline" onclick={() => (previewCutId = cut.id)}>Show preview</button>
										{/if}
									</div>
								{:else}
									<!-- Normal display row -->
									<div class="flex items-center gap-2 px-4 py-2 text-sm hover:bg-muted/20 transition-colors group">
										<button
											class="shrink-0 rounded px-2 py-0.5 text-[10px] font-bold uppercase transition-colors cursor-pointer {typeBadgeClass(cut.section_type)}"
											title="Click to cycle: front → back → exclude"
											onclick={() => cycleCutType(cut)}
										>{cut.section_type}</button>
										<span class="text-xs text-muted-foreground">p.{cut.page_number}</span>
										<span class="text-xs text-muted-foreground">#{cut.section_order}</span>
										{#if cut.front_text}
											<span class="text-xs text-success/70 truncate max-w-[150px]" title={cut.front_text}>Q: {cut.front_text}</span>
										{/if}
										{#if cut.back_text}
											<span class="text-xs text-primary/70 truncate max-w-[150px]" title={cut.back_text}>A: {cut.back_text}</span>
										{/if}
										{#if cut.tags}
											<span class="text-[10px] text-muted-foreground truncate max-w-[120px]">{cut.tags}</span>
										{/if}
										<div class="ml-auto flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
											<button class="text-xs text-muted-foreground hover:text-primary transition-colors px-1.5 py-0.5 rounded hover:bg-primary/10" onclick={() => (previewCutId = previewCutId === cut.id ? null : cut.id)} title="Preview image">
												<Eye class="h-3.5 w-3.5" />
											</button>
											<button class="text-xs text-muted-foreground hover:text-primary transition-colors px-1.5 py-0.5 rounded hover:bg-primary/10" onclick={() => startEditCut(cut)} title="Edit cut">
												<Pencil class="h-3.5 w-3.5" />
											</button>
											<button class="text-xs text-destructive/50 hover:text-destructive transition-colors px-1.5 py-0.5 rounded hover:bg-destructive/10" onclick={() => handleDeleteCut(cut.id)} title="Delete cut">
												<X class="h-3.5 w-3.5" />
											</button>
										</div>
									</div>
									{#if previewCutId === cut.id}
										<div class="px-4 py-2 bg-muted/10">
											<div class="rounded-lg border bg-white overflow-hidden max-w-md mx-auto">
												<img src={apiClient.getCutImageURL(bookId, cut.id)} alt="Cut preview" class="max-h-48 w-full object-contain" loading="lazy" />
											</div>
										</div>
									{/if}
								{/if}
							{/each}
						</div>
					{/if}
				</Card.Root>
				{/if}
			{/each}
		</div>
	{/if}

	{#if $workspace.cuts.length > 0}
		<!-- Action bar -->
		<div class="flex items-center gap-3">
			<Button variant="outline" onclick={() => workspace.setStep('auto-detect')} class="gap-1.5">
				<Zap class="h-4 w-4" />Auto-detect more
			</Button>
			<div class="flex-1"></div>
			<Button onclick={() => workspace.setStep('export')} class="gap-1.5">
				Continue to Export <ChevronRight class="h-4 w-4" />
			</Button>
		</div>
	{/if}
</div>

<!-- Clear all cuts confirmation -->
{#if clearConfirmOpen}
	<!-- Using a simple modal instead of native confirm() -->
	<div class="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onclick={() => clearConfirmOpen = false} role="dialog">
		<!-- svelte-ignore a11y_click_events_have_key_events -->
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<div class="rounded-lg border bg-background p-6 shadow-lg max-w-sm" onclick={(e) => e.stopPropagation()}>
			<h3 class="text-lg font-semibold">Delete all cuts?</h3>
			<p class="mt-2 text-sm text-muted-foreground">This will permanently delete all {$workspace.cuts.length} cuts. This action cannot be undone.</p>
			<div class="mt-4 flex justify-end gap-2">
				<Button variant="outline" size="sm" onclick={() => clearConfirmOpen = false}>Cancel</Button>
				<Button variant="destructive" size="sm" onclick={clearAllCuts}>Delete All</Button>
			</div>
		</div>
	</div>
{/if}
