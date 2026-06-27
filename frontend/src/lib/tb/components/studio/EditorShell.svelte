<script lang="ts">
	/**
	 * EditorShell — the unified studio editor (cuts mode).
	 *
	 * Composes: EditorHeader · ToolDock · StructurePanel (left) · EditorCanvas
	 * (centre) · InspectorPanel (right) · CommandPalette · Settings. Owns selection
	 * coordination, keyboard shortcuts, panel layout, and Anki export.
	 *
	 * Book/cuts come from the stores the book layout already hydrates
	 * (workspace + cutStore), so the shell only needs the bookId.
	 */
	import type { Cut } from '$lib/api/types';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { cutStore, allCuts } from '$lib/tb/stores/cutStore';
	import { editorStore } from '$lib/tb/stores/editorStore';
	import { workspace } from '$lib/tb/stores/bookWorkspace';
	import { pairCutsIntoCards } from '$lib/tb/utils/cut-pairing';
	import { createShortcutRegistry } from '$lib/tb/components/ankify/shortcutRegistry';
	import CommandPalette from '$lib/tb/components/ankify/CommandPalette.svelte';
	import EditorHeader from './EditorHeader.svelte';
	import ToolDock from './ToolDock.svelte';
	import StructurePanel from './StructurePanel.svelte';
	import EditorCanvas from './EditorCanvas.svelte';
	import InspectorPanel from './InspectorPanel.svelte';
	import ExportPanel from './ExportPanel.svelte';
	import RunPanel from './RunPanel.svelte';
	import TreeMode from './TreeMode.svelte';
	import AnnotatePanel from './AnnotatePanel.svelte';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';

	interface Props {
		bookId: number;
	}
	let { bookId }: Props = $props();

	// ── Store-derived state ───────────────────────────────────────────────
	let cuts = $derived($allCuts);
	let editor = $derived($editorStore);
	let mode = $derived(editor.mode);
	let book = $derived($workspace.book);
	let totalPages = $derived(book?.total_pages ?? 0);

	let frontCount = $derived(cuts.filter((c) => c.section_type === 'front').length);
	let backCount = $derived(cuts.filter((c) => c.section_type === 'back').length);
	let pairedCards = $derived.by(() => pairCutsIntoCards(cuts));
	let cardCount = $derived(pairedCards.length);

	let selectedCut = $derived.by(() => {
		const id = editor.primarySelectedId;
		return id ? (cuts.find((c) => c.id === id) ?? null) : null;
	});
	let pairedCut = $derived.by(() => {
		if (!selectedCut || selectedCut.section_type !== 'front') return null;
		const card = pairedCards.find((entry) => entry.front.some((c) => c.id === selectedCut!.id));
		return card?.back?.[0] ?? null;
	});

	// ── Canvas ref (for scroll-to) ────────────────────────────────────────
	let canvasRef = $state<EditorCanvas | null>(null);
	function scrollToCut(cut: Cut) {
		canvasRef?.scrollToCut(cut);
	}
	function scrollToPage(page: number) {
		canvasRef?.scrollToPage(page);
	}

	// ── Panel visibility (persisted) ──────────────────────────────────────
	let leftPanelOpen = $state(
		typeof localStorage !== 'undefined' ? localStorage.getItem('studio-left-panel') !== 'closed' : true
	);
	let rightPanelOpen = $state(
		typeof localStorage !== 'undefined' ? localStorage.getItem('studio-right-panel') !== 'closed' : true
	);
	function toggleLeftPanel() {
		leftPanelOpen = !leftPanelOpen;
		localStorage.setItem('studio-left-panel', leftPanelOpen ? 'open' : 'closed');
	}
	function toggleRightPanel() {
		rightPanelOpen = !rightPanelOpen;
		localStorage.setItem('studio-right-panel', rightPanelOpen ? 'open' : 'closed');
	}

	// ── UI dialogs ────────────────────────────────────────────────────────
	let showCommandPalette = $state(false);
	let showSettings = $state(false);
	let showExport = $state(false);
	let showRun = $state(false);
	let showAnnotate = $state(false);

	// Deep-link / redirect support: ?panel=export|run, ?tool=draw open on load.
	onMount(() => {
		const params = $page.url.searchParams;
		const panel = params.get('panel');
		if (panel === 'export') showExport = true;
		else if (panel === 'run') showRun = true;
		if (params.get('tool') === 'draw') editorStore.setTool('draw');
	});

	// ── Cut handlers ──────────────────────────────────────────────────────
	function handleUpdateCut(cutId: number, updates: Partial<Cut>) {
		cutStore.updateCut(cutId, updates);
	}
	async function handleDeleteCut(cutId: number) {
		await cutStore.deleteCut(cutId);
	}
	function handleDuplicateCut(cut: Cut) {
		const { id, created_at, updated_at, version, ...rest } = cut;
		cutStore.createCut(
			{ ...rest, section_order: cuts.length, label: `${rest.label ?? ''} (copy)`.trim() },
			'manual'
		);
	}
	async function handleBatchDelete() {
		const ids = [...editor.selectedIds];
		for (const id of ids) await cutStore.deleteCut(id);
		editorStore.deselectAll();
	}
	function handleBatchSetType(type: 'front' | 'back' | 'exclude') {
		for (const id of editor.selectedIds) cutStore.updateCut(id, { section_type: type });
	}

	function selectAndScroll(cut: Cut) {
		editorStore.selectCut(cut.id);
		scrollToCut(cut);
	}

	// ── Export (handled by the ExportPanel sheet) ─────────────────────────
	let canExport = $derived(cuts.filter((c) => c.section_type !== 'exclude').length > 0);

	// ── Shortcuts ─────────────────────────────────────────────────────────
	const shortcuts = createShortcutRegistry();
	shortcuts.add(
		{ id: 'tool-select', label: 'Tool: Select', category: 'view', handler: () => editorStore.setTool('select') },
		{ key: 'v' }
	);
	shortcuts.add(
		{ id: 'tool-draw', label: 'Tool: Draw cut', category: 'view', handler: () => editorStore.setTool('draw') },
		{ key: 'd' }
	);
	shortcuts.add(
		{ id: 'tool-pan', label: 'Tool: Pan', category: 'view', handler: () => editorStore.setTool('pan') },
		{ key: 'h' }
	);
	shortcuts.add(
		{
			id: 'set-type-front',
			label: 'Set type: Question',
			category: 'cut',
			handler: () => selectedCut && cutStore.updateCut(selectedCut.id, { section_type: 'front' }),
			enabled: () => !!selectedCut
		},
		{ key: 'q' }
	);
	shortcuts.add(
		{
			id: 'set-type-back',
			label: 'Set type: Answer',
			category: 'cut',
			handler: () => selectedCut && cutStore.updateCut(selectedCut.id, { section_type: 'back' }),
			enabled: () => !!selectedCut
		},
		{ key: 'a' }
	);
	shortcuts.add(
		{
			id: 'delete-cut',
			label: 'Delete selected cut',
			category: 'cut',
			handler: () => selectedCut && cutStore.deleteCut(selectedCut.id),
			enabled: () => !!selectedCut
		},
		{ key: 'Delete' }
	);
	shortcuts.add({ id: 'undo', label: 'Undo', category: 'edit', handler: () => cutStore.undo() }, { key: 'z', meta: true });
	shortcuts.add(
		{ id: 'redo', label: 'Redo', category: 'edit', handler: () => cutStore.redo() },
		{ key: 'z', meta: true, shift: true }
	);
	shortcuts.add(
		{ id: 'deselect', label: 'Deselect all', category: 'cut', handler: () => editorStore.deselectAll() },
		{ key: 'Escape' }
	);
	shortcuts.add(
		{ id: 'toggle-left', label: 'Toggle left panel', category: 'view', handler: toggleLeftPanel },
		{ key: '[', meta: true }
	);
	shortcuts.add(
		{ id: 'toggle-right', label: 'Toggle right panel', category: 'view', handler: toggleRightPanel },
		{ key: ']', meta: true }
	);
	shortcuts.add(
		{ id: 'export', label: 'Export Anki deck', category: 'export', handler: () => (showExport = true) },
		{ key: 'e', meta: true, shift: true }
	);
	shortcuts.add(
		{ id: 'run', label: 'Run an algorithm', category: 'navigate', handler: () => (showRun = true) },
		{ key: 'r' }
	);
	shortcuts.add(
		{ id: 'command-palette', label: 'Command palette', category: 'navigate', handler: () => (showCommandPalette = true) },
		{ key: 'k', meta: true }
	);
	shortcuts.add(
		{ id: 'settings', label: 'Settings', category: 'view', handler: () => (showSettings = true) },
		{ key: ',', meta: true }
	);

	$effect(() => {
		function handleKeydown(e: KeyboardEvent) {
			shortcuts.dispatch(e);
		}
		window.addEventListener('keydown', handleKeydown);
		return () => window.removeEventListener('keydown', handleKeydown);
	});

	const selectionModes: { id: 'click-drag' | 'double-click' | 'continuous'; label: string; desc: string }[] = [
		{ id: 'click-drag', label: 'Click & Drag', desc: 'Press, drag, release to create a cut.' },
		{ id: 'double-click', label: 'Double Click', desc: 'Click to set start, click again to set end.' },
		{ id: 'continuous', label: 'Continuous', desc: 'Auto-starts from the last cut — no gaps.' }
	];
</script>

{#if !book}
	<div class="flex h-[60vh] items-center justify-center">
		<p class="text-sm text-muted-foreground">Loading editor…</p>
	</div>
{:else}
	<div class="flex h-[calc(100vh-var(--book-workspace-header,10.5rem))] min-h-[560px] flex-col overflow-hidden">
		<EditorHeader
			{mode}
			onSetMode={(m) => editorStore.setMode(m)}
			{totalPages}
			{frontCount}
			{backCount}
			{cardCount}
			leftOpen={leftPanelOpen}
			rightOpen={rightPanelOpen}
			exporting={false}
			{canExport}
			onToggleLeft={toggleLeftPanel}
			onToggleRight={toggleRightPanel}
			onCommand={() => (showCommandPalette = true)}
			onRun={() => (showRun = true)}
			onExport={() => (showExport = true)}
			onSettings={() => (showSettings = true)}
		/>

		{#if mode === 'tree'}
			<TreeMode {bookId} />
		{:else}
			<div class="relative flex min-h-0 flex-1">
			<div
				class="shrink-0 overflow-hidden border-r bg-background transition-[width] duration-200 ease-out"
				style="width: {leftPanelOpen ? '268px' : '0px'}"
				aria-hidden={!leftPanelOpen}
			>
				<div class="h-full w-[268px]">
					<StructurePanel
						{bookId}
						{cuts}
						selectedIds={editor.selectedIds}
						onSelectCut={selectAndScroll}
						onScrollToCut={scrollToCut}
						onScrollToPage={scrollToPage}
						onBatchDelete={handleBatchDelete}
						onBatchSetType={handleBatchSetType}
						onDeselectAll={() => editorStore.deselectAll()}
					/>
				</div>
			</div>

			<div class="relative min-w-0 flex-1">
				<div class="absolute left-3 top-1/2 z-30 -translate-y-1/2">
					<ToolDock onAnnotate={() => (showAnnotate = true)} />
				</div>
				<EditorCanvas bind:this={canvasRef} {bookId} {totalPages} />
			</div>

			<div
				class="shrink-0 overflow-hidden border-l bg-background transition-[width] duration-200 ease-out"
				style="width: {rightPanelOpen ? '340px' : '0px'}"
				aria-hidden={!rightPanelOpen}
			>
				<div class="h-full w-[340px]">
					<InspectorPanel
						cut={selectedCut}
						{pairedCut}
						{bookId}
						onUpdateCut={handleUpdateCut}
						onDeleteCut={handleDeleteCut}
						onDuplicateCut={handleDuplicateCut}
						onClose={() => editorStore.deselectAll()}
					/>
				</div>
			</div>
		</div>
		{/if}
	</div>
{/if}

<CommandPalette
	bind:open={showCommandPalette}
	actions={shortcuts.getActions()}
	getShortcutFor={(id) => shortcuts.getShortcutFor(id)}
	onExecute={(id) => shortcuts.execute(id)}
	onOpenChange={(open) => (showCommandPalette = open)}
/>

<ExportPanel bind:open={showExport} {bookId} />

<RunPanel bind:open={showRun} {bookId} />

<AnnotatePanel bind:open={showAnnotate} {bookId} />

<Dialog.Root bind:open={showSettings}>
	<Dialog.Content class="max-w-md" showCloseButton>
		<Dialog.Header>
			<Dialog.Title>Editor settings</Dialog.Title>
			<Dialog.Description>How the Draw tool creates cuts.</Dialog.Description>
		</Dialog.Header>
		<div class="space-y-3 py-2">
			{#each selectionModes as mode (mode.id)}
				<button
					onclick={() => editorStore.setDrawMode(mode.id)}
					class="w-full rounded-xl border-2 p-3 text-left transition-all {editor.drawMode === mode.id
						? 'border-primary bg-primary/10'
						: 'border-border hover:border-muted-foreground/30 hover:bg-muted'}"
				>
					<div class="text-sm font-semibold text-foreground">{mode.label}</div>
					<div class="text-xs text-muted-foreground">{mode.desc}</div>
				</button>
			{/each}
		</div>
		<Dialog.Footer>
			<Button onclick={() => (showSettings = false)}>Done</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>
