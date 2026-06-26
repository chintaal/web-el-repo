<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { goto, beforeNavigate } from '$app/navigation';
	import UniversalPreview from '$lib/tb/components/pdf/UniversalPreview.svelte';
	import TreeOutline from '$lib/tb/components/tree/TreeOutline.svelte';
	import DeckBuilder from '$lib/tb/components/tree/DeckBuilder.svelte';
	import HeadingAssist from '$lib/tb/components/tree/HeadingAssist.svelte';
	import {
		treeStore, findNode, findParent, findBlockOwner, nodeOverlays, orderedBlocks
	} from '$lib/tb/stores/treeStore';
	import type { TreeBlockOverlay, HeadingExample } from '$lib/api/types';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();
	const bookId = data.bookId as number;
	const book = data.book;

	let ts = $derived($treeStore);
	let tree = $derived(ts.tree);

	let selectedNode = $derived(findNode(tree, ts.selectedNodeId ?? ''));
	let selectedBlock = $derived.by(() => {
		if (!tree || !ts.selectedBlockId) return null;
		const owner = findBlockOwner(tree, ts.selectedBlockId);
		return owner?.content_blocks.find((b) => b.block_id === ts.selectedBlockId) ?? null;
	});

	let showDiagnostics = $state(false);
	let showDeckBuilder = $state(false);
	let drawMode = $state(false);

	// Heading-assist (teach-by-example) state — assist lives here because the
	// page owns the canvas-draw flow that collects example heading regions.
	let showAssist = $state(false);
	let assistArmed = $state(false);
	let assistLevel = $state(0);
	let assistExamples = $state<HeadingExample[]>([]);
	// While marking, the canvas is forced into draw mode and draws become examples.
	let effectiveDrawMode = $derived(drawMode || (showAssist && assistArmed));

	// ── Resizable three-zone layout (persisted) ──────────────────────────────
	let leftW = $state(320);
	let rightW = $state(340);

	onMount(() => {
		const l = Number(localStorage.getItem('tb:treeLeftW'));
		const r = Number(localStorage.getItem('tb:treeRightW'));
		if (l > 160 && l < 720) leftW = l;
		if (r > 200 && r < 720) rightW = r;
	});

	function startResize(which: 'left' | 'right', e: PointerEvent) {
		e.preventDefault();
		const startX = e.clientX;
		const startW = which === 'left' ? leftW : rightW;
		const move = (ev: PointerEvent) => {
			const dx = ev.clientX - startX;
			if (which === 'left') leftW = Math.max(200, Math.min(640, startW + dx));
			else rightW = Math.max(240, Math.min(640, startW - dx));
		};
		const up = () => {
			window.removeEventListener('pointermove', move);
			window.removeEventListener('pointerup', up);
			localStorage.setItem('tb:treeLeftW', String(leftW));
			localStorage.setItem('tb:treeRightW', String(rightW));
		};
		window.addEventListener('pointermove', move);
		window.addEventListener('pointerup', up);
	}

	// ── Lifecycle + durability ────────────────────────────────────────────────
	$effect(() => {
		treeStore.init(bookId);
		void treeStore.load();
	});

	// Flush before SPA navigation away from the editor.
	beforeNavigate(async () => {
		if ($treeStore.dirty) await treeStore.flushSave();
	});

	// Warn (and best-effort flush) on hard reload / tab close. The localStorage
	// draft written on every mutation is the real safety net (restored on load).
	function handleBeforeUnload(e: BeforeUnloadEvent) {
		if (!$treeStore.dirty) return;
		void treeStore.flushSave();
		e.preventDefault();
		e.returnValue = '';
	}

	onDestroy(() => { void treeStore.flushSave().finally(() => treeStore.reset()); });

	function range(a: number, b: number): number[] {
		const out: number[] = [];
		for (let i = Math.max(1, a); i <= b; i++) out.push(i);
		return out;
	}

	let pages = $derived.by(() => {
		if (!tree) return [];
		if (ts.scopeWholeBook || !selectedNode) return range(1, tree.total_pages);
		return range(selectedNode.page_start, selectedNode.page_end);
	});

	let overlays = $derived.by((): TreeBlockOverlay[] => {
		if (!selectedNode) return [];
		return nodeOverlays(selectedNode, selectedNode.children.length > 0);
	});

	// Canvas-originated selection must NOT scroll the viewport (focus = false).
	function onOverlayClick(ov: TreeBlockOverlay, additive = false) {
		if (additive) { treeStore.toggleSelection(ov.id); return; }
		const owner = findBlockOwner(tree, ov.id);
		if (owner) treeStore.selectBlock(owner.node_id, ov.id, false);
	}

	function handleOverlayChange(id: string, bbox: [number, number, number, number]) {
		const owner = findBlockOwner(tree, id);
		if (owner) treeStore.updateBlock(owner.node_id, id, { bbox });
	}

	function handleOverlayCreate(pageNumber: number, bbox: [number, number, number, number]) {
		// While the assist drawer is armed, a draw records an example heading
		// (page + region + level) instead of creating a content block.
		if (showAssist && assistArmed) {
			assistExamples = [...assistExamples, { page: pageNumber, bbox, level: assistLevel }];
			return;
		}
		treeStore.addDrawnBlock(pageNumber, bbox);
		drawMode = false;
	}

	async function runAssistDetect() {
		if (!assistExamples.length) return;
		await treeStore.assistDetect(assistExamples);
		assistExamples = [];
		assistArmed = false;
		showAssist = false;
	}

	function handleOverlayDelete(id: string) {
		const owner = findBlockOwner(tree, id);
		if (owner) treeStore.deleteBlock(owner.node_id, id);
	}

	function handleMarquee(ids: string[], additive: boolean) {
		if (additive) {
			const next = new Set([...ts.selectedBlockIds, ...ids]);
			treeStore.setSelection([...next]);
		} else {
			treeStore.setSelection(ids);
		}
	}

	function handleOverlaysMove(ids: string[], dx: number, dy: number) {
		treeStore.nudgeBlocks(ids, dx, dy);
	}

	function handleKeydown(e: KeyboardEvent) {
		const t = e.target as HTMLElement | null;
		if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return;
		if (e.key === 'v' || e.key === 'V') { drawMode = false; }
		if (e.key === 'd' || e.key === 'D') { drawMode = true; }
		if (e.key === 'Escape') { treeStore.clearSelection(); drawMode = false; }
		if ((e.key === 'Delete' || e.key === 'Backspace') && ts.selectedBlockIds.size) {
			e.preventDefault();
			treeStore.deleteBlocks([...ts.selectedBlockIds]);
		}
		// Arrow-key nudge of the selected block(s) — fine-grained coordinate control.
		if (ts.selectedBlockIds.size && e.key.startsWith('Arrow')) {
			e.preventDefault();
			const step = e.shiftKey ? 0.01 : 0.002;
			const dx = e.key === 'ArrowLeft' ? -step : e.key === 'ArrowRight' ? step : 0;
			const dy = e.key === 'ArrowUp' ? -step : e.key === 'ArrowDown' ? step : 0;
			if (dx || dy) treeStore.nudgeBlocks([...ts.selectedBlockIds], dx, dy);
		}
		if ((e.metaKey || e.ctrlKey) && e.key === 'z' && !e.shiftKey) { e.preventDefault(); treeStore.undo(); }
		if ((e.metaKey || e.ctrlKey) && e.key === 'z' && e.shiftKey) { e.preventDefault(); treeStore.redo(); }
	}

	async function reparse() {
		if (tree && !confirm('Re-parse this book? This replaces the current tree (your edits will be lost).')) return;
		await treeStore.parse(true);
	}

	const ROLES =['paragraph', 'definition', 'theorem', 'example', 'code', 'list_item', 'figure', 'figure_caption', 'table_caption'];

	const SAVE_LABEL: Record<string, string> = {
		saving: 'Saving…', saved: 'Saved', recovering: 'Recovering…',
		'offline-draft': 'Restored draft', error: 'Save failed', idle: '',
	};
</script>

<svelte:head><title>Tree Cutter · {book?.title ?? 'Book'}</title></svelte:head>
<svelte:window onkeydown={handleKeydown} onbeforeunload={handleBeforeUnload} />

<div class="flex h-[calc(100vh-0px)] flex-col">
	<!-- Header -->
	<header class="flex items-center justify-between gap-3 border-b bg-background/95 px-4 py-2.5 backdrop-blur">
		<div class="flex min-w-0 items-center gap-3">
			<button class="rounded-md border px-2 py-1 text-sm text-muted-foreground hover:bg-muted"
				onclick={() => goto(`/tb/books/${bookId}`)}>← Book</button>
			<div class="min-w-0">
				<h1 class="truncate text-sm font-semibold">{book?.title ?? `Book ${bookId}`}</h1>
				<p class="truncate text-xs text-muted-foreground">Knowledge-tree cutter</p>
			</div>
		</div>

		<div class="flex items-center gap-2 text-xs">
			<span class="min-w-[5.5rem] text-right
				{ts.saveState === 'error' ? 'text-destructive'
					: ts.saveState === 'saved' ? 'text-success'
					: ts.saveState === 'offline-draft' ? 'text-warning-foreground'
					: 'text-muted-foreground'}">
				{SAVE_LABEL[ts.saveState] ?? (ts.dirty ? 'Unsaved' : '')}
			</span>

			<button class="rounded-md border px-2 py-1 hover:bg-muted" onclick={() => treeStore.undo()} title="Undo (⌘Z)">↺</button>
			<button class="rounded-md border px-2 py-1 hover:bg-muted" onclick={() => treeStore.redo()} title="Redo (⌘⇧Z)">↻</button>

			{#if tree}
				<span class="h-4 w-px bg-border"></span>
				<!-- Canvas tool selector (Figma-style) -->
				<div class="flex items-center rounded-md border" title="Canvas tool">
					<button
						type="button"
						class="rounded-l-md px-2 py-1 transition {!drawMode ? 'bg-primary text-primary-foreground' : 'hover:bg-muted'}"
						onclick={() => (drawMode = false)}
						title="Select / move blocks (V)"
					>Select</button>
					<button
						type="button"
						class="rounded-r-md border-l px-2 py-1 transition {drawMode ? 'bg-success text-success-foreground' : 'hover:bg-muted'}"
						onclick={() => (drawMode = true)}
						title="Draw new block on canvas (D)"
					>Draw</button>
				</div>

				<span class="h-4 w-px bg-border"></span>
				<button class="rounded-md border px-2 py-1 hover:bg-muted" onclick={() => (showDiagnostics = !showDiagnostics)}>Diagnostics</button>
				<button class="rounded-md border px-2.5 py-1 hover:bg-muted" onclick={() => (showAssist = true)} title="Teach-by-example heading detection">Assist</button>
				<button class="rounded-md bg-primary px-2.5 py-1 font-medium text-primary-foreground hover:opacity-90" onclick={() => (showDeckBuilder = true)}>Deck builder</button>
				<button class="rounded-md border px-2.5 py-1 hover:bg-muted" onclick={reparse}>Re-parse</button>
			{/if}
		</div>
	</header>

	{#if showDiagnostics && tree}
		<div class="border-b bg-muted/30 px-4 py-2 text-xs">
			<span class="mr-3">method: <b>{tree.detection_method ?? '—'}</b></span>
			<span class="mr-3">confidence: <b>{tree.detection_confidence ?? '—'}</b></span>
			<span class="mr-3">pages: <b>{tree.total_pages}</b></span>
			<span>warnings: <b>{tree.warnings?.length ?? 0}</b></span>
			{#if tree.warnings?.length}
				<ul class="mt-1 max-h-24 overflow-y-auto text-muted-foreground">
					{#each tree.warnings.slice(0, 30) as w}<li>• {w}</li>{/each}
				</ul>
			{/if}
		</div>
	{/if}

	<!-- Body -->
	<div class="relative flex min-h-0 flex-1">
		{#if ts.loading || ts.parsing}
			<div class="flex flex-1 items-center justify-center text-sm text-muted-foreground">
				{ts.parsing ? 'Parsing the PDF into a tree… (this can take a moment for large books)' : 'Loading…'}
			</div>
		{:else if ts.error && !tree}
			<div class="flex flex-1 flex-col items-center justify-center gap-3 text-sm">
				<p class="text-destructive">{ts.error}</p>
				<button class="rounded-md border px-3 py-1.5 hover:bg-muted" onclick={() => treeStore.load()}>Retry</button>
			</div>
		{:else if !tree}
			<div class="flex flex-1 flex-col items-center justify-center gap-3">
				<p class="text-sm text-muted-foreground">This book hasn't been parsed into a tree yet.</p>
				<button class="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90"
					onclick={() => treeStore.parse(false)}>Parse this book</button>
			</div>
		{:else if tree.status === 'error'}
			<div class="flex flex-1 flex-col items-center justify-center gap-3 text-sm">
				<p class="text-destructive">{tree.error ?? 'Parsing failed.'}</p>
				<button class="rounded-md border px-3 py-1.5 hover:bg-muted" onclick={reparse}>Try again</button>
			</div>
		{:else}
			<!-- Three docked, resizable zones: outline · canvas · inspector -->
			<div
				class="grid min-h-0 flex-1"
				style="grid-template-columns: {leftW}px 5px minmax(0,1fr) 5px {rightW}px;"
			>
				<!-- Left: tree outline -->
				<aside class="min-h-0 overflow-hidden border-r">
					<TreeOutline />
				</aside>

				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<div
					class="cursor-col-resize bg-border/40 transition-colors hover:bg-primary/40"
					onpointerdown={(e) => startResize('left', e)}
					role="separator"
					aria-orientation="vertical"
				></div>

				<!-- Center: canvas (the dominant stage) -->
				<section class="min-h-0 min-w-0 bg-muted/10 p-3">
					<UniversalPreview
						{bookId}
						pageNumbers={pages}
						{overlays}
						activeOverlayId={ts.selectedBlockId}
						selectedOverlayIds={ts.selectedBlockIds}
						{onOverlayClick}
						overlaysEditable={true}
						drawMode={effectiveDrawMode}
						onOverlayChange={handleOverlayChange}
						onOverlayCreate={handleOverlayCreate}
						onOverlayDelete={handleOverlayDelete}
						onOverlaysMove={handleOverlaysMove}
						onMarqueeSelect={handleMarquee}
						focusPage={ts.focus.page}
						focusY={ts.focus.y}
						focusNonce={ts.focus.nonce}
						class="h-full"
					/>
				</section>

				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<div
					class="cursor-col-resize bg-border/40 transition-colors hover:bg-primary/40"
					onpointerdown={(e) => startResize('right', e)}
					role="separator"
					aria-orientation="vertical"
				></div>

				<!-- Right: inspector -->
				<aside class="flex min-h-0 flex-col overflow-y-auto border-l bg-card">
					<div class="border-b px-3 py-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
						Inspector
						{#if ts.selectedBlockIds.size > 1}
							<span class="ml-1 normal-case text-foreground">· {ts.selectedBlockIds.size} blocks</span>
						{/if}
					</div>

					{#if ts.selectedBlockIds.size > 1}
						<!-- Bulk editor -->
						<div class="space-y-2 p-3 text-xs">
							<p class="text-muted-foreground">{ts.selectedBlockIds.size} blocks selected.</p>
							<label class="block">
								<span class="text-muted-foreground">Set role for all</span>
								<select class="mt-0.5 w-full rounded border bg-background px-1 py-1"
									onchange={(e) => treeStore.setBlocksRole([...ts.selectedBlockIds], (e.currentTarget as HTMLSelectElement).value)}>
									<option value="" selected disabled>—</option>
									{#each ROLES as r}<option value={r}>{r}</option>{/each}
								</select>
							</label>
							<button class="w-full rounded border border-destructive/40 px-2 py-1 text-destructive hover:bg-destructive/10"
								onclick={() => treeStore.deleteBlocks([...ts.selectedBlockIds])}>Delete {ts.selectedBlockIds.size} blocks</button>
						</div>
					{:else if selectedBlock}
						{@const owner = findBlockOwner(tree, selectedBlock.block_id)}
						<div class="space-y-2 p-3 text-xs">
							<div class="flex items-center justify-between">
								<span class="font-semibold uppercase tracking-wide text-muted-foreground">Block · {selectedBlock.role}</span>
								<span class="text-muted-foreground">p{selectedBlock.page_index}</span>
							</div>
							<label class="block">
								<span class="text-muted-foreground">Role</span>
								<select class="mt-0.5 w-full rounded border bg-background px-1 py-1"
									value={selectedBlock.role}
									onchange={(e) => owner && treeStore.updateBlock(owner.node_id, selectedBlock.block_id, { role: (e.currentTarget as HTMLSelectElement).value })}>
									{#each ROLES as r}<option value={r}>{r}</option>{/each}
								</select>
							</label>
							<label class="block">
								<span class="text-muted-foreground">Text</span>
								<textarea class="mt-0.5 h-28 w-full rounded border bg-background px-1.5 py-1 font-mono text-[11px]"
									value={selectedBlock.text}
									onchange={(e) => owner && treeStore.updateBlock(owner.node_id, selectedBlock.block_id, { text: (e.currentTarget as HTMLTextAreaElement).value })}
								></textarea>
							</label>
							{#if Array.isArray(selectedBlock.bbox)}
								<div class="grid grid-cols-4 gap-1 text-[10px] text-muted-foreground">
									<span>x {selectedBlock.bbox[0].toFixed(3)}</span>
									<span>y {selectedBlock.bbox[1].toFixed(3)}</span>
									<span>w {(selectedBlock.bbox[2] - selectedBlock.bbox[0]).toFixed(3)}</span>
									<span>h {(selectedBlock.bbox[3] - selectedBlock.bbox[1]).toFixed(3)}</span>
								</div>
							{/if}
							<label class="flex items-center gap-2">
								<input type="checkbox" checked={selectedBlock.testable}
									onchange={(e) => owner && treeStore.updateBlock(owner.node_id, selectedBlock.block_id, { testable: (e.currentTarget as HTMLInputElement).checked })} />
								<span>Testable (becomes a draft card)</span>
							</label>
							<div class="flex flex-wrap gap-1.5 pt-1">
								{#if owner}
									<button class="rounded border px-2 py-1 hover:bg-muted"
										onclick={() => treeStore.splitAtBlock(owner.node_id, selectedBlock.block_id)}>Split here</button>
									{@const parent = findParent(tree.root, owner.node_id)}
									{#if parent}
										{@const sibs = parent.children}
										{@const idx = sibs.findIndex((c) => c.node_id === owner.node_id)}
										{#if idx > 0}
											<button class="rounded border px-2 py-1 hover:bg-muted"
												onclick={() => treeStore.moveBlock(owner.node_id, selectedBlock.block_id, sibs[idx - 1].node_id)}>↑ prev section</button>
										{/if}
										{#if idx < sibs.length - 1}
											<button class="rounded border px-2 py-1 hover:bg-muted"
												onclick={() => treeStore.moveBlock(owner.node_id, selectedBlock.block_id, sibs[idx + 1].node_id)}>↓ next section</button>
										{/if}
									{/if}
									<button class="rounded border border-destructive/40 px-2 py-1 text-destructive hover:bg-destructive/10"
										onclick={() => treeStore.deleteBlock(owner.node_id, selectedBlock.block_id)}>Delete</button>
								{/if}
							</div>
						</div>
					{:else if selectedNode}
						<!-- Node summary when nothing is selected on the canvas -->
						<div class="space-y-2 p-3 text-xs">
							<div class="font-semibold">{selectedNode.title}</div>
							<p class="text-muted-foreground">
								pages {selectedNode.page_start}–{selectedNode.page_end} ·
								{selectedNode.content_blocks.length} blocks
							</p>
							<p class="text-muted-foreground">Click a block on the canvas, or press <b>D</b> to draw a new one.</p>
							{#if orderedBlocks(selectedNode).length}
								<ul class="mt-1 space-y-0.5">
									{#each orderedBlocks(selectedNode).slice(0, 40) as b (b.block_id)}
										<!-- svelte-ignore a11y_click_events_have_key_events a11y_no_noninteractive_element_interactions -->
										<li class="cursor-pointer truncate rounded px-1 py-0.5 hover:bg-muted"
											onclick={() => treeStore.selectBlock(selectedNode.node_id, b.block_id)}>
											<span class="text-muted-foreground">{b.role}</span> · {b.text.slice(0, 60) || '(empty)'}
										</li>
									{/each}
								</ul>
							{/if}
						</div>
					{:else}
						<div class="p-3 text-xs text-muted-foreground">Select a node or block to edit it.</div>
					{/if}
				</aside>
			</div>
		{/if}

		{#if showDeckBuilder && tree && tree.status !== 'error'}
			<DeckBuilder {bookId} onClose={() => (showDeckBuilder = false)} />
		{/if}

		{#if showAssist && tree}
			<HeadingAssist
				examples={assistExamples}
				level={assistLevel}
				armed={assistArmed}
				busy={ts.parsing}
				onSetLevel={(l) => (assistLevel = l)}
				onToggleArm={() => (assistArmed = !assistArmed)}
				onRemove={(i) => (assistExamples = assistExamples.filter((_, j) => j !== i))}
				onClear={() => (assistExamples = [])}
				onDetect={runAssistDetect}
				onClose={() => { showAssist = false; assistArmed = false; }}
			/>
		{/if}
	</div>
</div>
