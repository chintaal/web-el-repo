<script lang="ts">
	import { apiClient } from '$lib/api/client';
	import {
		workspace,
		chapterList,
		processingUnitList,
		activePreviewScope,
		findChapterById,
		previewHighlightedChapterId
	} from '$lib/tb/stores/bookWorkspace';
	import type { ChapterTreeNode, DetectionStatus, DetectionMode } from '$lib/api/client';
	import PdfSectionPreview from '$lib/tb/components/pdf/PdfSectionPreview.svelte';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import Download from '@lucide/svelte/icons/download';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import FolderOpen from '@lucide/svelte/icons/folder-open';
	import File from '@lucide/svelte/icons/file';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import Layers3 from '@lucide/svelte/icons/layers-3';
	import Eye from '@lucide/svelte/icons/eye';

	let { data } = $props();

	let detection = $state<DetectionStatus | null>(null);
	let isDetecting = $state(false);
	let isSplitting = $state(false);
	let isUpdatingInclusion = $state(false);
	let splitDone = $state(false);
	let error = $state('');
	let checkedChapters = $state<Set<number>>(new Set());
	let collapsedNodes = $state<Set<number>>(new Set());

	let detectionMode = $state<DetectionMode>('legacy');
	let markdownText = $state('');
	let legacyIndexPdfFile = $state<globalThis.File | null>(null);
	let markdownFile = $state<globalThis.File | null>(null);

	let tree = $derived($workspace.tree);
	let stats = $derived($workspace.stats);
	let flatChapters = $derived($chapterList);
	let processingUnits = $derived($processingUnitList);
	let previewScope = $derived($activePreviewScope);
	let highlightedNodeId = $derived($previewHighlightedChapterId);

	let includedCount = $derived(flatChapters.filter((chapter) => !chapter.excluded).length);
	let excludedCount = $derived(flatChapters.length - includedCount);
	let checkedCount = $derived(checkedChapters.size);
	let splitUnitCount = $derived(
		processingUnits.filter((unit) => unit.root.status === 'split').length
	);
	let activeNode = $derived(findChapterById(tree, $workspace.activeChapterId));
	let activeUnitLabel = $derived(
		previewScope?.focusNode && previewScope.focusNode.id !== previewScope.unit.root.id
			? `${previewScope.focusNode.title} inside ${previewScope.mode} ${previewScope.scopeNode.title}`
			: previewScope?.scopeNode.title ?? 'Nothing selected'
	);
	let memberRootMap = $derived.by(() => {
		const map = new Map<number, number>();
		for (const unit of processingUnits) {
			for (const member of unit.members) {
				map.set(member.id, unit.root.id);
			}
		}
		return map;
	});

	$effect(() => {
		const validIds = new Set(flatChapters.map((chapter) => chapter.id));
		const next = new Set([...checkedChapters].filter((id) => validIds.has(id)));
		if (next.size !== checkedChapters.size) {
			checkedChapters = next;
		}
	});

	$effect(() => {
		if ($workspace.activeChapterId == null && processingUnits.length > 0) {
			workspace.setActiveChapter(processingUnits[0].root.id, 'merged');
		}
	});

	const LEVEL_LABELS: Record<number, string> = {
		0: 'Chapter',
		1: 'Section',
		2: 'Subsection',
		3: 'Topic'
	};
	const LEVEL_COLORS: Record<number, string> = {
		0: 'bg-primary/15 text-primary border-primary/25',
		1: 'bg-info/15 text-info border-info/25',
		2: 'bg-info/10 text-info/70 border-info/15',
		3: 'bg-muted text-muted-foreground border-border'
	};

	async function loadData() {
		try {
			await workspace.refresh(data.bookId);
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Failed to load';
		}
	}

	loadData();

	async function detectChapters() {
		isDetecting = true;
		error = '';
		try {
			if (detectionMode === 'legacy_index' && legacyIndexPdfFile) {
				detection = await apiClient.detectLegacyIndex(data.bookId, legacyIndexPdfFile, false);
			} else if (detectionMode === 'markdown') {
				if (markdownFile) {
					const text = await markdownFile.text();
					detection = await apiClient.detectChapters(data.bookId, false, 'markdown', text);
				} else {
					detection = await apiClient.detectChapters(
						data.bookId,
						false,
						'markdown',
						markdownText
					);
				}
			} else {
				detection = await apiClient.detectChapters(data.bookId, false, detectionMode);
			}
			await loadData();
			splitDone = false;
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Detection failed';
		} finally {
			isDetecting = false;
		}
	}

	async function splitIncluded() {
		const ids = processingUnits.map((unit) => unit.root.id);
		if (ids.length === 0) return;
		isSplitting = true;
		error = '';
		try {
			await apiClient.splitChapters(data.bookId, ids);
			splitDone = true;
			await loadData();
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Split failed';
		} finally {
			isSplitting = false;
		}
	}

	function toggleChecked(id: number) {
		const next = new Set(checkedChapters);
		if (next.has(id)) next.delete(id);
		else next.add(id);
		checkedChapters = next;
	}

	function checkAllVisible() {
		checkedChapters = new Set(flatChapters.map((chapter) => chapter.id));
	}

	function clearChecked() {
		checkedChapters = new Set();
	}

	async function includeSelectedOnly() {
		if (checkedChapters.size === 0 || isUpdatingInclusion) return;
		isUpdatingInclusion = true;
		error = '';
		try {
			await workspace.includeOnly([...checkedChapters]);
			splitDone = false;
			await loadData();
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Failed to replace inclusion';
		} finally {
			isUpdatingInclusion = false;
		}
	}

	async function excludeChecked() {
		if (checkedChapters.size === 0 || isUpdatingInclusion) return;
		isUpdatingInclusion = true;
		error = '';
		try {
			await workspace.batchExclude([...checkedChapters], true, 'manual');
			checkedChapters = new Set();
			splitDone = false;
			await loadData();
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Failed to exclude chapters';
		} finally {
			isUpdatingInclusion = false;
		}
	}

	async function addBackChecked() {
		if (checkedChapters.size === 0 || isUpdatingInclusion) return;
		isUpdatingInclusion = true;
		error = '';
		try {
			await workspace.batchExclude([...checkedChapters], false);
			splitDone = false;
			await loadData();
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Failed to add chapters back';
		} finally {
			isUpdatingInclusion = false;
		}
	}

	function toggleCollapse(id: number) {
		const next = new Set(collapsedNodes);
		if (next.has(id)) next.delete(id);
		else next.add(id);
		collapsedNodes = next;
	}

	function activateNode(node: ChapterTreeNode) {
		if (node.excluded) return;
		workspace.setActiveChapter(node.id, 'auto');
	}

	function handleRowKeydown(event: KeyboardEvent, node: ChapterTreeNode) {
		if (event.key !== 'Enter' && event.key !== ' ') return;
		event.preventDefault();
		activateNode(node);
	}

	async function deleteAllChapters() {
		if (!confirm('Delete all detected chapters? This cannot be undone.')) return;
		try {
			await apiClient.deleteAllChapters(data.bookId);
			await loadData();
			checkedChapters = new Set();
			splitDone = false;
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Delete failed';
		}
	}

	async function downloadAllZip() {
		try {
			const blob = await apiClient.downloadAllChaptersZip(data.bookId);
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			const safeTitle = (data.book?.title?.trim() || `book_${data.bookId}`).replace(/[\\/:*?"<>|]/g, '_');
			a.download = `${safeTitle}_chapters.zip`;
			a.click();
			URL.revokeObjectURL(url);
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Download failed';
		}
	}
</script>

<main class="px-6 py-8">
	<div class="mx-auto max-w-[1400px] space-y-6">
		<div>
			<h2 class="text-xl font-semibold">Chapter Splitter</h2>
			<p class="mt-1 text-sm text-muted-foreground">
				Detect structure, define strict inclusion, and preview the exact processing unit that
				will move through the pipeline.
			</p>
		</div>

		{#if error}
			<Alert.Root variant="destructive">
				<AlertTriangle class="h-4 w-4" />
				<Alert.Description>{error}</Alert.Description>
			</Alert.Root>
		{/if}

		<Card.Root>
			<Card.Header class="pb-3">
				<Card.Title class="text-base">Detection Method</Card.Title>
			</Card.Header>
			<Card.Content class="space-y-4">
				<div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
					{#each [
						{ value: 'legacy', label: 'Auto' },
						{ value: 'legacy_index', label: 'Index PDF' },
						{ value: 'markdown', label: 'Markdown' }
					] as mode}
						<button
							class="rounded-lg border px-3 py-2 text-sm transition-colors {detectionMode === mode.value
								? 'border-primary bg-primary/5 font-medium text-primary'
								: 'hover:bg-muted/50'}"
							onclick={() => (detectionMode = mode.value as DetectionMode)}
						>
							{mode.label}
						</button>
					{/each}
				</div>

				{#if detectionMode === 'markdown'}
					<div class="space-y-3">
						<Label>Markdown outline</Label>
						<textarea
							bind:value={markdownText}
							rows={8}
							placeholder="# Chapter 1: Introduction&#10;## 1.1 Background&#10;# Chapter 2: Methods"
							class="w-full resize-y rounded-lg border bg-background px-4 py-3 font-mono text-sm outline-none focus:border-primary"
						></textarea>
						<div class="flex items-center gap-2">
							<span class="text-xs text-muted-foreground">Or upload:</span>
							<Input
								type="file"
								accept=".md,.txt"
								onchange={(event) =>
									(markdownFile = (event.target as HTMLInputElement).files?.[0] ?? null)}
								class="max-w-xs"
							/>
						</div>
					</div>
				{:else if detectionMode === 'legacy_index'}
					<div class="space-y-2">
						<Label>Index PDF upload</Label>
						<Input
							type="file"
							accept=".pdf"
							onchange={(event) =>
								(legacyIndexPdfFile = (event.target as HTMLInputElement).files?.[0] ?? null)}
						/>
						<p class="text-xs text-muted-foreground">
							A regex parser extracts entries from the helper TOC PDF and maps them to physical
							pages in the main book.
						</p>
					</div>
				{/if}

				<Button onclick={detectChapters} disabled={isDetecting} class="gap-2">
					{#if isDetecting}
						<Loader2 class="h-4 w-4 animate-spin" />
					{/if}
					Detect Chapters
				</Button>

				{#if detection}
					<p class="text-xs text-muted-foreground">
						Last detection: {detection.chapters_detected} items via {detection.detection_method}.
					</p>
				{/if}
			</Card.Content>
		</Card.Root>

		{#if stats}
			<div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
				{#each [
					{ label: 'Detected nodes', value: stats.total },
					{ label: 'Included nodes', value: includedCount },
					{ label: 'Excluded nodes', value: excludedCount },
					{ label: 'Processing units', value: processingUnits.length },
					{ label: 'Split units', value: splitUnitCount }
				] as stat}
					<Card.Root>
						<Card.Content class="pt-5 pb-4 text-center">
							<div class="text-2xl font-bold">{stat.value}</div>
							<div class="text-xs text-muted-foreground">{stat.label}</div>
						</Card.Content>
					</Card.Root>
				{/each}
			</div>
		{/if}

		{#if tree.length > 0}
			<Card.Root>
				<Card.Content class="space-y-4 pt-5">
					<div class="flex flex-wrap items-center gap-2">
						<Button
							onclick={splitIncluded}
							disabled={isSplitting || processingUnits.length === 0}
							size="sm"
							class="gap-2"
						>
							{#if isSplitting}
								<Loader2 class="h-4 w-4 animate-spin" />
							{/if}
							Split Included Units ({processingUnits.length})
						</Button>
						<Button
							variant="outline"
							onclick={includeSelectedOnly}
							disabled={isUpdatingInclusion || checkedCount === 0}
							size="sm"
						>
							Include Selected
						</Button>
						<Button
							variant="outline"
							onclick={excludeChecked}
							disabled={isUpdatingInclusion || checkedCount === 0}
							size="sm"
						>
							Exclude Selected
						</Button>
						<Button
							variant="outline"
							onclick={addBackChecked}
							disabled={isUpdatingInclusion || checkedCount === 0}
							size="sm"
						>
							Add Back Selected
						</Button>
						<Button
							variant="outline"
							onclick={downloadAllZip}
							size="sm"
							class="gap-1.5"
							disabled={splitUnitCount === 0}
						>
							<Download class="h-3.5 w-3.5" />
							Download Extracted ZIP
						</Button>
						<div class="ml-auto flex items-center gap-2">
							<Button variant="ghost" size="sm" onclick={checkAllVisible}>
								Check All
							</Button>
							<Button variant="ghost" size="sm" onclick={clearChecked}>
								Clear
							</Button>
							<Button
								variant="ghost"
								size="sm"
								class="text-destructive"
								onclick={deleteAllChapters}
							>
								<Trash2 class="mr-1.5 h-3.5 w-3.5" />
								Delete All
							</Button>
						</div>
					</div>

					<div class="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
						<span>{includedCount} included</span>
						<span>{excludedCount} excluded</span>
						<span>{processingUnits.length} pipeline unit{processingUnits.length === 1 ? '' : 's'}</span>
						<span>{checkedCount} checked</span>
						<span>{$workspace.previewMode} preview</span>
						<span class="truncate">Preview: {activeUnitLabel}</span>
					</div>
				</Card.Content>
			</Card.Root>

			{#if splitDone}
				<Alert.Root>
					<CheckCircle2 class="h-4 w-4" />
					<Alert.Description>
						Split complete. Only the current included processing units were extracted.
					</Alert.Description>
				</Alert.Root>
			{/if}

			<div class="grid gap-6 xl:grid-cols-[minmax(24rem,31rem)_minmax(0,1fr)]">
				<div class="space-y-6">
					<Card.Root>
						<Card.Header class="pb-3">
							<Card.Title class="flex items-center gap-2 text-base">
								<Layers3 class="size-4 text-primary" />
								Processing Units
							</Card.Title>
							<Card.Description>
								Top-level included nodes become the only pipeline blocks. Included children stay
								visible, but they merge into their nearest included parent.
							</Card.Description>
						</Card.Header>
						<Card.Content class="space-y-2">
							{#if processingUnits.length === 0}
								<p class="text-sm text-muted-foreground">
									Nothing is currently included. Add a node back from the sidebar or select one
									and use Include Selected.
								</p>
							{:else}
								{#each processingUnits as unit (unit.id)}
									<button
										type="button"
										class="w-full rounded-xl border px-3 py-3 text-left transition {previewScope?.unit.id === unit.id
											? 'border-primary bg-primary/5 shadow-sm shadow-primary/10'
											: 'hover:bg-muted/40'}"
										onclick={() => workspace.setActiveChapter(unit.root.id, 'merged')}
									>
										<div class="flex items-start justify-between gap-3">
											<div class="min-w-0">
												<div class="truncate font-medium">{unit.root.title}</div>
												<p class="mt-1 text-xs text-muted-foreground">
													Pages {unit.root.start_page}-{unit.root.end_page} · {unit.includedPages}
													included · {unit.members.length} node{unit.members.length === 1 ? '' : 's'}
												</p>
											</div>
											<div class="flex shrink-0 items-center gap-1.5">
												<Badge variant="outline" class="text-[10px]">
													{LEVEL_LABELS[unit.root.level] ?? `L${unit.root.level}`}
												</Badge>
												{#if unit.root.status === 'split'}
													<Badge
														variant="outline"
														class="border-success/25 bg-success/15 text-[10px] text-success"
													>
														SPLIT
													</Badge>
												{/if}
											</div>
										</div>
									</button>
								{/each}
							{/if}
						</Card.Content>
					</Card.Root>

					<Card.Root>
						<Card.Header class="pb-3">
							<Card.Title class="text-base">Detected Structure</Card.Title>
							<Card.Description>
								Clicks on included nodes jump the preview immediately. Excluded nodes stay visible,
								but they do not open the preview until you add them back.
							</Card.Description>
						</Card.Header>
						<Card.Content class="py-2">
							{#each tree as node (node.id)}
								{@render treeNode(node, 0)}
							{/each}
						</Card.Content>
					</Card.Root>
				</div>

				<div class="xl:sticky xl:top-24 xl:h-[calc(100vh-8rem)]">
					<PdfSectionPreview bookId={data.bookId} scope={previewScope ?? null} />
				</div>
			</div>
		{/if}
	</div>
</main>

{#snippet treeNode(node: ChapterTreeNode, depth: number)}
	{@const hasChildren = (node.children?.length ?? 0) > 0}
	{@const isCollapsed = collapsedNodes.has(node.id)}
	{@const isSplit = node.status === 'split'}
	{@const isChecked = checkedChapters.has(node.id)}
	{@const isExcluded = node.excluded}
	{@const isActive = highlightedNodeId === node.id}
	{@const isSelected = activeNode?.id === node.id}
	{@const unitRootId = memberRootMap.get(node.id)}
	{@const isProcessingRoot = !isExcluded && unitRootId === node.id}
	{@const isMergedChild = !isExcluded && unitRootId != null && unitRootId !== node.id}
	<div>
		<div
			class="group flex items-center gap-2 rounded-lg px-3 py-2 transition-colors {isExcluded
				? 'opacity-55'
				: 'hover:bg-muted/50'} {isSelected
				? 'bg-primary/5 ring-1 ring-primary/15'
				: isActive
					? 'bg-info/5 ring-1 ring-info/15'
					: ''}"
			style="padding-left: {12 + depth * 20}px"
			onclick={() => activateNode(node)}
			onkeydown={(event) => handleRowKeydown(event, node)}
			role="button"
			tabindex="0"
			title={isExcluded ? 'Excluded from the pipeline' : 'Open preview'}
		>
			{#if hasChildren}
				<button
					type="button"
					class="shrink-0 rounded p-0.5 hover:bg-muted"
					onclick={(event) => {
						event.stopPropagation();
						toggleCollapse(node.id);
					}}
				>
					<ChevronRight class="size-4 transition-transform {isCollapsed ? '' : 'rotate-90'}" />
				</button>
			{:else}
				<div class="w-5 shrink-0"></div>
			{/if}

			<input
				type="checkbox"
				checked={isChecked}
				onclick={(event) => {
					event.stopPropagation();
					toggleChecked(node.id);
				}}
				class="size-4 shrink-0 cursor-pointer rounded border-border text-primary"
			/>

			{#if hasChildren}
				<FolderOpen class="size-4 shrink-0 {isExcluded ? 'text-muted-foreground/50' : 'text-primary/70'}" />
			{:else}
				<File class="size-4 shrink-0 {isExcluded ? 'text-muted-foreground/50' : 'text-muted-foreground'}" />
			{/if}

			<div class="flex min-w-0 flex-1 items-center gap-2">
				<span class="truncate text-sm {isExcluded ? 'italic text-muted-foreground' : ''}">
					{node.title}
				</span>
				<Badge variant="outline" class="text-[10px] {LEVEL_COLORS[node.level] ?? ''}">
					{LEVEL_LABELS[node.level] ?? `L${node.level}`}
				</Badge>
				{#if isProcessingRoot}
					<Badge variant="outline" class="border-primary/25 bg-primary/10 text-[10px] text-primary">
						UNIT
					</Badge>
				{:else if isMergedChild}
					<Badge variant="outline" class="border-info/20 bg-info/10 text-[10px] text-info">
						MERGED
					</Badge>
				{/if}
				{#if isActive && !isSelected && !isExcluded}
					<Badge variant="outline" class="border-info/20 bg-info/10 text-[10px] text-info">
						READING
					</Badge>
				{/if}
				{#if isExcluded}
					<Badge
						variant="outline"
						class="border-destructive/25 bg-destructive/10 text-[10px] text-destructive/70"
					>
						EXCLUDED
					</Badge>
				{/if}
				{#if isSplit && isProcessingRoot}
					<Badge
						variant="outline"
						class="border-success/25 bg-success/15 text-[10px] text-success"
					>
						SPLIT
					</Badge>
				{/if}
			</div>

			<div class="flex shrink-0 items-center gap-2 text-xs text-muted-foreground">
				{#if !isExcluded}
					<Eye class="size-3.5 text-primary/70 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100" />
				{/if}
				<span>p.{node.start_page}-{node.end_page}</span>
			</div>
		</div>

		{#if hasChildren && !isCollapsed}
			{#each node.children as child (child.id)}
				{@render treeNode(child, depth + 1)}
			{/each}
		{/if}
	</div>
{/snippet}
