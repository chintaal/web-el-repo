<script lang="ts">
	import {
		workspace,
		estimateCardCount,
		getDescendantIds,
		chapterList,
		excludedPageSet,
		totalCardCount
	} from '$lib/tb/stores/bookWorkspace';
	import { allCuts } from '$lib/tb/stores/cutStore';
	import type { ChapterTreeNode } from '$lib/api/client';
	import { apiClient } from '$lib/api/client';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import FolderOpen from '@lucide/svelte/icons/folder-open';
	import File from '@lucide/svelte/icons/file';
	import Eye from '@lucide/svelte/icons/eye';
	import EyeOff from '@lucide/svelte/icons/eye-off';
	import X from '@lucide/svelte/icons/x';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Search from '@lucide/svelte/icons/search';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Trash2 from '@lucide/svelte/icons/trash-2';

	interface Props {
		open: boolean;
		onClose: () => void;
	}
	let { open, onClose }: Props = $props();

	// ── State ──
	let searchQuery = $state('');
	let collapsed = $state<Set<number>>(new Set());
	let checked = $state<Set<number>>(new Set());
	let busy = $state(false);
	let previewId = $state<number | null>(null);
	let cleanupCuts = $state(false); // whether to delete cuts on excluded pages

	// ── Auto-suggest patterns ──
	const NON_LEARNING_PATTERNS = [
		/^preface$/i, /^foreword$/i, /^acknowledgement/i, /^about\s+the\s+author/i,
		/^index$/i, /^subject\s+index$/i, /^author\s+index$/i, /^name\s+index$/i,
		/^appendix/i, /^appendices$/i,
		/^glossary$/i, /^glossary\s+of/i,
		/^references$/i, /^bibliography$/i, /^further\s+reading/i, /^suggested\s+reading/i,
		/^table\s+of\s+contents$/i, /^contents$/i, /^list\s+of\s+(figures|tables|abbreviations|symbols)/i,
		/^copyright/i, /^dedication$/i, /^colophon$/i,
		/^cover$/i, /^title\s+page$/i, /^half[\s-]title/i,
		/^errata$/i, /^corrections$/i,
		/^solutions?\s+(manual|to)/i, /^answer\s+key/i,
	];

	function isNonLearningTitle(title: string): boolean {
		const trimmed = title.trim();
		return NON_LEARNING_PATTERNS.some((p) => p.test(trimmed));
	}

	// ── Derived ──
	let flatChapters = $derived($chapterList);

	function selectSuggestedExclusions() {
		const suggested = flatChapters.filter((n) => !n.excluded && isNonLearningTitle(n.title));
		if (suggested.length === 0) return;
		checked = new Set(suggested.map((n) => n.id));
	}

	let suggestedCount = $derived(
		flatChapters.filter((n) => !n.excluded && isNonLearningTitle(n.title)).length
	);
	let filteredTree = $derived(
		searchQuery.trim()
			? filterTree($workspace.tree, searchQuery.trim().toLowerCase())
			: $workspace.tree
	);
	let allChecked = $derived(checked.size > 0 && checked.size === flatChapters.length);
	let excludedCount = $derived(flatChapters.filter((n) => n.excluded).length);
	let includedCount = $derived(flatChapters.length - excludedCount);
	// Page-level stats
	let excludedPageCount = $derived.by(() => {
		const pages = new Set<number>();
		for (const n of flatChapters) {
			if (n.excluded) {
				for (let p = n.start_page; p <= n.end_page; p++) pages.add(p);
			}
		}
		return pages.size;
	});
	let totalPages = $derived($workspace.book?.total_pages ?? 0);

	// ── Card impact estimation ──
	let currentExcludedPages = $derived($excludedPageSet);
	let currentCardCount = $derived($totalCardCount);
	let impactAfterExclude = $derived.by(() => {
		const checkedNotExcluded = [...checked].filter((id) => {
			const node = flatChapters.find((n) => n.id === id);
			return node && !node.excluded;
		});
		if (checkedNotExcluded.length === 0) return null;
		const simPages = new Set(currentExcludedPages);
		for (const id of checkedNotExcluded) {
			const node = flatChapters.find((n) => n.id === id);
			if (node) {
				for (let p = node.start_page; p <= node.end_page; p++) simPages.add(p);
			}
		}
		const simCount = estimateCardCount($allCuts, simPages);
		return { before: currentCardCount, after: simCount, removed: currentCardCount - simCount };
	});

	const LEVEL_LABELS: Record<number, string> = { 0: 'Parts/Chapters', 1: 'Sections', 2: 'Subsections', 3: 'Topics' };
	const LEVEL_COLORS: Record<number, string> = { 0: 'text-primary', 1: 'text-info', 2: 'text-info/70', 3: 'text-muted-foreground' };

	// ── Helpers ──

	function filterTree(nodes: ChapterTreeNode[], query: string): ChapterTreeNode[] {
		return nodes
			.map((node) => {
				const childMatch = filterTree(node.children ?? [], query);
				const selfMatch = node.title.toLowerCase().includes(query);
				if (selfMatch || childMatch.length > 0) {
					return { ...node, children: selfMatch ? (node.children ?? []) : childMatch };
				}
				return null;
			})
			.filter(Boolean) as ChapterTreeNode[];
	}

	function toggleCollapse(id: number) {
		const next = new Set(collapsed);
		if (next.has(id)) next.delete(id);
		else next.add(id);
		collapsed = next;
	}

	function toggleCheck(id: number) {
		const next = new Set(checked);
		if (next.has(id)) next.delete(id);
		else next.add(id);
		checked = next;
	}

	// ── Selection helpers ──

	function selectAll() {
		checked = new Set(flatChapters.map((n) => n.id));
	}

	function selectNone() {
		checked = new Set();
	}

	function selectByLevel(level: number) {
		checked = new Set(flatChapters.filter((n) => n.level === level).map((n) => n.id));
	}

	function selectExcluded() {
		checked = new Set(flatChapters.filter((n) => n.excluded).map((n) => n.id));
	}

	function selectIncluded() {
		checked = new Set(flatChapters.filter((n) => !n.excluded).map((n) => n.id));
	}

	/** Select a node and all its descendants. */
	function selectSubtree(nodeId: number) {
		const next = new Set(checked);
		next.add(nodeId);
		for (const id of getDescendantIds($workspace.tree, nodeId)) {
			next.add(id);
		}
		checked = next;
	}

	/** Deselect a node and all its descendants. */
	function deselectSubtree(nodeId: number) {
		const descendantIds = new Set(getDescendantIds($workspace.tree, nodeId));
		descendantIds.add(nodeId);
		checked = new Set([...checked].filter((id) => !descendantIds.has(id)));
	}

	/** Toggle subtree selection: if any in subtree are unchecked, select all; otherwise deselect all. */
	function toggleSubtreeSelection(nodeId: number) {
		const subtreeIds = [nodeId, ...getDescendantIds($workspace.tree, nodeId)];
		const allSelected = subtreeIds.every((id) => checked.has(id));
		if (allSelected) {
			deselectSubtree(nodeId);
		} else {
			selectSubtree(nodeId);
		}
	}

	// ── Actions: use workspace store (single source of truth) ──

	async function excludeChecked() {
		if (checked.size === 0) return;
		busy = true;
		try {
			const checkedList = [...checked];
			const allSuggested = checkedList.every((id) => {
				const node = flatChapters.find((n) => n.id === id);
				return node && isNonLearningTitle(node.title);
			});
			const reason = allSuggested ? 'auto' : 'manual';

			// Collect pages for optional cut cleanup before exclusion state changes
			let pagesToClean: Set<number> | undefined;
			if (cleanupCuts) {
				pagesToClean = new Set<number>();
				for (const id of checked) {
					const node = flatChapters.find((n) => n.id === id);
					if (node && !node.excluded) {
						for (let p = node.start_page; p <= node.end_page; p++) pagesToClean.add(p);
					}
				}
			}

			// Exclude via store — optimistic update happens immediately
			await workspace.batchExclude(checkedList, true, reason);

			// Cleanup cuts after exclusion
			if (pagesToClean && pagesToClean.size > 0) {
				await workspace.deleteCutsOnPages(pagesToClean);
			}

			checked = new Set();
		} finally {
			busy = false;
		}
	}

	async function includeChecked() {
		if (checked.size === 0) return;
		busy = true;
		try {
			// Include via store — optimistic update happens immediately
			await workspace.batchExclude([...checked], false);
			checked = new Set();
		} finally {
			busy = false;
		}
	}

	async function toggleSingleExclude(id: number) {
		busy = true;
		try {
			// Toggle via store — optimistic update happens immediately
			await workspace.toggleExclude(id);
		} finally {
			busy = false;
		}
	}

	/** Exclude an entire subtree (node + descendants). */
	async function excludeSubtree(nodeId: number) {
		const ids = [nodeId, ...getDescendantIds($workspace.tree, nodeId)];
		const notExcluded = ids.filter((id) => {
			const node = flatChapters.find((n) => n.id === id);
			return node && !node.excluded;
		});
		if (notExcluded.length === 0) return;
		busy = true;
		try {
			await workspace.batchExclude(notExcluded, true, 'manual');
		} finally {
			busy = false;
		}
	}

	/** Include an entire subtree (node + descendants). */
	async function includeSubtree(nodeId: number) {
		const ids = [nodeId, ...getDescendantIds($workspace.tree, nodeId)];
		const excluded = ids.filter((id) => {
			const node = flatChapters.find((n) => n.id === id);
			return node && node.excluded;
		});
		if (excluded.length === 0) return;
		busy = true;
		try {
			await workspace.batchExclude(excluded, false);
		} finally {
			busy = false;
		}
	}

	// Distinct levels present in the tree
	let presentLevels = $derived([...new Set(flatChapters.map((n) => n.level))].sort());
</script>

{#if open}
	<!-- Backdrop -->
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<div
		class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm"
		onclick={() => { if (!busy) onClose(); }}
		role="button"
		tabindex="-1"
	>
		<!-- Modal -->
		<!-- svelte-ignore a11y_click_events_have_key_events -->
		<div
			class="relative flex h-[85vh] w-[90vw] max-w-5xl flex-col overflow-hidden rounded-xl border bg-background shadow-2xl"
			onclick={(e) => e.stopPropagation()}
			role="dialog"
			tabindex="-1"
		>
			<!-- Header -->
			<div class="flex items-center justify-between border-b px-6 py-4">
				<div>
					<h2 class="text-lg font-semibold">Manage Chapters</h2>
					<p class="text-sm text-muted-foreground">
						{flatChapters.length} chapters · <span class="text-success">{includedCount} included</span> ·
						<span class="text-destructive/70">{excludedCount} excluded</span>
						{#if excludedPageCount > 0}
							· <span class="text-muted-foreground/60">{excludedPageCount} of {totalPages} pages excluded</span>
						{/if}
					</p>
				</div>
				<button
					class="rounded-lg p-2 hover:bg-muted disabled:opacity-40"
					onclick={onClose}
					disabled={busy}
					title={busy ? 'Please wait…' : 'Close'}
				>
					{#if busy}
						<Loader2 class="size-5 animate-spin text-muted-foreground" />
					{:else}
						<X class="size-5" />
					{/if}
				</button>
			</div>

			<!-- Toolbar -->
			<div class="flex flex-wrap items-center gap-2 border-b px-6 py-3">
				<!-- Search -->
				<div class="relative flex-1">
					<Search class="absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
					<input
						type="text"
						placeholder="Search chapters..."
						class="w-full rounded-lg border bg-muted/50 py-2 pl-9 pr-3 text-sm outline-none focus:ring-2 focus:ring-primary/30"
						bind:value={searchQuery}
					/>
				</div>

				<!-- Level quick selects -->
				<div class="flex items-center gap-1">
					<span class="text-xs text-muted-foreground">Select:</span>
					<button class="rounded px-2 py-1 text-xs text-primary hover:bg-primary/10" onclick={selectAll}>All</button>
					<button class="rounded px-2 py-1 text-xs text-muted-foreground hover:bg-muted" onclick={selectNone}>None</button>
					{#each presentLevels as level}
						<button
							class="rounded px-2 py-1 text-xs {LEVEL_COLORS[level] ?? 'text-muted-foreground'} hover:bg-muted"
							onclick={() => selectByLevel(level)}
						>
							L{level}
						</button>
					{/each}
					<button class="rounded px-2 py-1 text-xs text-destructive/70 hover:bg-destructive/10" onclick={selectExcluded}>Excluded</button>
					<button class="rounded px-2 py-1 text-xs text-success hover:bg-success/10" onclick={selectIncluded}>Included</button>
					{#if suggestedCount > 0}
						<button
							class="flex items-center gap-1 rounded px-2 py-1 text-xs text-warning hover:bg-warning/10"
							onclick={selectSuggestedExclusions}
							title="Auto-detect non-learning sections (Preface, Index, Appendix, etc.)"
						>
							<Sparkles class="size-3" />
							Auto ({suggestedCount})
						</button>
					{/if}
				</div>

				<!-- Actions -->
				<div class="flex items-center gap-1.5">
					<button
						class="rounded-lg bg-destructive/10 px-3 py-1.5 text-xs font-medium text-destructive transition hover:bg-destructive/20 disabled:opacity-40"
						onclick={excludeChecked}
						disabled={checked.size === 0 || busy}
					>
						Exclude ({checked.size})
					</button>
					<button
						class="rounded-lg bg-success/10 px-3 py-1.5 text-xs font-medium text-success transition hover:bg-success/20 disabled:opacity-40"
						onclick={includeChecked}
						disabled={checked.size === 0 || busy}
					>
						Add Back ({checked.size})
					</button>
				</div>
			</div>

			<!-- Card impact + cleanup options bar -->
			{#if checked.size > 0}
				<div class="flex flex-wrap items-center gap-3 border-b bg-muted/30 px-6 py-2">
					{#if impactAfterExclude && impactAfterExclude.removed > 0}
						<span class="text-xs text-destructive/80">
							Excluding will remove ~<strong>{impactAfterExclude.removed}</strong> cards
							({impactAfterExclude.before} → {impactAfterExclude.after})
						</span>
					{/if}
					<label class="flex items-center gap-1.5 text-xs text-muted-foreground">
						<input
							type="checkbox"
							bind:checked={cleanupCuts}
							class="size-3 rounded border-border text-destructive"
						/>
						<Trash2 class="size-3" />
						Delete cuts on excluded pages
					</label>
				</div>
			{/if}

			<!-- Tree -->
			<div class="flex-1 overflow-y-auto px-2 py-2">
				{#if filteredTree.length === 0}
					<p class="py-12 text-center text-sm text-muted-foreground">
						{searchQuery ? 'No chapters match your search' : 'No chapters detected'}
					</p>
				{:else}
					{#each filteredTree as node (node.id)}
						{@render managerNode(node, 0)}
					{/each}
				{/if}
			</div>

			<!-- Footer stats -->
			{#if excludedCount > 0}
				<div class="border-t px-6 py-3">
					<div class="mb-2 flex items-center justify-between text-xs">
						<span class="text-muted-foreground">
							<span class="font-medium text-success">{includedCount}</span> included ·
							<span class="font-medium text-destructive/70">{excludedCount}</span> excluded
						</span>
						<span class="text-muted-foreground/60">{Math.round((includedCount / flatChapters.length) * 100)}% active</span>
					</div>
					<div class="h-1.5 w-full overflow-hidden rounded-full bg-muted">
						<div
							class="h-full rounded-full bg-primary transition-all"
							style="width: {(includedCount / flatChapters.length) * 100}%"
						></div>
					</div>
				</div>
			{/if}

			<!-- Preview overlay -->
			{#if previewId}
				<div class="absolute bottom-4 right-4 z-10 w-64 overflow-hidden rounded-lg border bg-background shadow-xl">
					<div class="flex items-center justify-between border-b px-3 py-1.5 text-xs font-medium">
						Preview
						<button class="rounded p-0.5 hover:bg-muted" onclick={() => (previewId = null)}>
							<X class="size-3" />
						</button>
					</div>
					<img
						src={apiClient.getChapterPreviewUrl(previewId)}
						alt="Preview"
						class="w-full"
						loading="lazy"
					/>
				</div>
			{/if}
		</div>
	</div>
{/if}

<!-- ── Node snippet ── -->

{#snippet managerNode(node: ChapterTreeNode, depth: number)}
	{@const hasChildren = (node.children?.length ?? 0) > 0}
	{@const isCollapsed = collapsed.has(node.id)}
	{@const isChecked = checked.has(node.id)}
	{@const isExcluded = node.excluded}
	{@const isSuggested = !isExcluded && isNonLearningTitle(node.title)}

	<div>
		<div
			class="group flex items-center gap-2 rounded-lg px-2 py-1.5 transition-colors hover:bg-muted/60 {isExcluded ? 'opacity-50' : ''}"
			style="padding-left: {12 + depth * 20}px"
		>
			<!-- Expand -->
			{#if hasChildren}
				<button class="shrink-0 rounded p-0.5 hover:bg-muted" onclick={() => toggleCollapse(node.id)}>
					<ChevronRight class="size-3.5 text-muted-foreground transition-transform {isCollapsed ? '' : 'rotate-90'}" />
				</button>
			{:else}
				<div class="w-5 shrink-0"></div>
			{/if}

			<!-- Checkbox -->
			<input
				type="checkbox"
				checked={isChecked}
				onchange={() => toggleCheck(node.id)}
				class="size-3.5 cursor-pointer rounded border-border text-primary"
			/>

			<!-- Icon -->
			{#if hasChildren}
				<FolderOpen class="size-4 shrink-0 {isExcluded ? 'text-muted-foreground/50' : LEVEL_COLORS[node.level] ?? 'text-muted-foreground'}" />
			{:else}
				<File class="size-4 shrink-0 {isExcluded ? 'text-muted-foreground/50' : LEVEL_COLORS[node.level] ?? 'text-muted-foreground'}" />
			{/if}

			<!-- Title -->
			<span class="min-w-0 flex-1 truncate text-sm {isExcluded ? 'line-through text-muted-foreground' : 'text-foreground'}">
				{node.title}
			</span>

			<!-- Page range -->
			<span class="shrink-0 text-xs text-muted-foreground/60">
				pp. {node.start_page}–{node.end_page}
			</span>

			<!-- Status badges -->
			{#if isSuggested}
				<span
					class="shrink-0 rounded border border-warning/25 bg-warning/10 px-1.5 py-0.5 text-[9px] font-semibold text-warning"
					title="Auto-detected as non-learning content"
				>
					NON-LEARNING
				</span>
			{/if}
			{#if isExcluded}
				<span
					class="shrink-0 rounded border border-destructive/25 bg-destructive/10 px-1.5 py-0.5 text-[9px] font-semibold text-destructive/70"
					title="Excluded"
				>
					EXCLUDED
				</span>
			{/if}
			{#if node.status === 'split'}
				<span class="shrink-0 rounded border border-success/25 bg-success/15 px-1.5 py-0.5 text-[9px] font-semibold text-success {isExcluded ? 'opacity-50' : ''}">
					SPLIT
				</span>
			{/if}

			<!-- Actions -->
			<div class="flex shrink-0 items-center gap-0.5 opacity-0 transition-opacity group-hover:opacity-100">
				{#if hasChildren}
					<button
						title="Select subtree"
						class="rounded p-1 text-[9px] font-medium transition hover:bg-primary/10 text-primary/70"
						onclick={() => toggleSubtreeSelection(node.id)}
						disabled={busy}
					>
						SUB
					</button>
				{/if}
				<button
					title={isExcluded ? 'Add back this chapter' : 'Exclude this chapter'}
					class="rounded p-1 transition {isExcluded ? 'hover:bg-success/20' : 'hover:bg-destructive/20'}"
					onclick={() => toggleSingleExclude(node.id)}
					disabled={busy}
				>
					{#if isExcluded}
						<EyeOff class="size-3.5 text-destructive/60" />
					{:else}
						<Eye class="size-3.5 text-foreground/60" />
					{/if}
				</button>
				{#if hasChildren}
					<button
						title={isExcluded ? 'Add back this section' : 'Exclude this section'}
						class="rounded p-1 text-[9px] font-medium transition {isExcluded ? 'hover:bg-success/10 text-success/70' : 'hover:bg-destructive/10 text-destructive/70'}"
						onclick={() => isExcluded ? includeSubtree(node.id) : excludeSubtree(node.id)}
						disabled={busy}
					>
						{isExcluded ? 'ADD BACK' : 'EXCLUDE'}
					</button>
				{/if}
				<button
					title="Preview"
					class="rounded p-1 transition hover:bg-muted"
					onclick={() => (previewId = previewId === node.id ? null : node.id)}
				>
					<Eye class="size-3.5 text-muted-foreground" />
				</button>
			</div>
		</div>

		{#if hasChildren && !isCollapsed}
			{#each node.children as child (child.id)}
				{@render managerNode(child, depth + 1)}
			{/each}
		{/if}
	</div>
{/snippet}
