<script lang="ts">
	/**
	 * RunPanel — one place to pick an algorithm/pipeline and run it.
	 *
	 * Auto-detect cuts → writes a reviewable "proposed layer" (ghost overlays on the
	 * canvas); Accept commits via the real auto-cutter accept endpoint. Detect
	 * chapters → refreshes the structure tree. CV cards and learned-model anchoring
	 * are noted as follow-ups (the standalone auto-cutter keeps those until parity).
	 */
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import type { DetectionMode } from '$lib/api/types';
	import { cutStore, proposedCuts, hasProposed } from '$lib/tb/stores/cutStore';
	import { workspace, chapterList } from '$lib/tb/stores/bookWorkspace';
	import { applyAutoAcceptPolicy, buildSavePayload, buildAnchors } from '$lib/tb/utils/auto-cutter-helpers';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Textarea } from '$lib/components/ui/textarea/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Network from '@lucide/svelte/icons/network';
	import Play from '@lucide/svelte/icons/play';
	import Check from '@lucide/svelte/icons/check';
	import X from '@lucide/svelte/icons/x';
	import Loader2 from '@lucide/svelte/icons/loader-2';

	interface Props {
		bookId: number;
		open: boolean;
		onOpenChange?: (open: boolean) => void;
	}
	let { bookId, open = $bindable(), onOpenChange }: Props = $props();

	let algo = $state<'auto' | 'chapters'>('auto');
	let running = $state(false);

	let proposed = $derived($proposedCuts);
	let reviewing = $derived($hasProposed);

	// ── Auto-detect options ───────────────────────────────────────────────
	let protectFigures = $state(true);
	let protectTables = $state(true);
	let useQuestionDetection = $state(false);
	let useAutoSegment = $state(false);
	let useTwoStageCuts = $state(true);
	let useReliablePipeline = $state(true);
	let useLearnedModel = $state(false);
	let useAnchors = $state(false);

	const autoToggles: { key: string; label: string; get: () => boolean; set: (v: boolean) => void; hint: string }[] = [
		{ key: 'fig', label: 'Protect figures', get: () => protectFigures, set: (v) => (protectFigures = v), hint: 'Skip regions containing figures' },
		{ key: 'tab', label: 'Protect tables', get: () => protectTables, set: (v) => (protectTables = v), hint: 'Skip table regions' },
		{ key: 'q', label: 'Question detection', get: () => useQuestionDetection, set: (v) => (useQuestionDetection = v), hint: 'Scan text for Q&A phrasing' },
		{ key: 'seg', label: 'Auto-segment', get: () => useAutoSegment, set: (v) => (useAutoSegment = v), hint: 'Detect section boundaries by font metrics' },
		{ key: 'two', label: 'Two-stage cuts', get: () => useTwoStageCuts, set: (v) => (useTwoStageCuts = v), hint: 'Aggressive pass then refine' },
		{ key: 'rel', label: 'Reliable pipeline', get: () => useReliablePipeline, set: (v) => (useReliablePipeline = v), hint: 'Safety invariants (non-overlapping, figure cards)' },
		{ key: 'lm', label: 'Use learned model', get: () => useLearnedModel, set: (v) => (useLearnedModel = v), hint: 'Apply a CV classifier trained on this book (train it in the standalone Auto-Cutter)' }
	];

	// ── Chapter detection options ─────────────────────────────────────────
	let detectMode = $state<DetectionMode>('auto');
	let markdownText = $state('');
	let forceRedetect = $state(false);
	const detectModes: { value: DetectionMode; label: string }[] = [
		{ value: 'auto', label: 'Auto' },
		{ value: 'legacy', label: 'Layout/font' },
		{ value: 'markdown', label: 'From markdown' }
	];

	// ── Runs ──────────────────────────────────────────────────────────────
	async function runAuto() {
		running = true;
		try {
			const anchors = useAnchors ? buildAnchors($workspace.tree, new Set($chapterList.map((c) => c.id))) : [];
			const res = await apiClient.generateAutoCuts(bookId, anchors, {
				protectFigures,
				protectTables,
				useQuestionDetection,
				useAutoSegment,
				useTwoStageCuts,
				useReliablePipeline,
				useLearnedModel
			});
			cutStore.setProposed(res.cuts, 'auto-cutter');
			if (res.cuts.length === 0) toast.info('No cuts proposed — try different options.');
			else toast.success(`${res.cuts.length} cuts proposed — review on the canvas, then Accept.`);
		} catch (e) {
			toast.error(e instanceof Error ? e.message : 'Auto-detect failed');
		} finally {
			running = false;
		}
	}

	async function acceptProposed(policy: 'recommended' | 'all') {
		const list = proposed;
		if (list.length === 0) return;
		const ids =
			policy === 'all' ? new Set(list.map((c) => c.temp_id)) : applyAutoAcceptPolicy(list).acceptedIds;
		const payload = buildSavePayload(list, ids);
		if (payload.length === 0) {
			toast.info('Nothing matched the accept policy.');
			return;
		}
		running = true;
		try {
			await apiClient.acceptAutoCuts(bookId, payload);
			await cutStore.hydrate(bookId);
			cutStore.clearProposed();
			toast.success(`Accepted ${payload.length} cuts`);
		} catch (e) {
			toast.error(e instanceof Error ? e.message : 'Failed to accept cuts');
		} finally {
			running = false;
		}
	}

	function rejectProposed() {
		cutStore.clearProposed();
	}

	async function runDetect() {
		running = true;
		try {
			await apiClient.detectChapters(
				bookId,
				forceRedetect,
				detectMode,
				detectMode === 'markdown' ? markdownText : undefined
			);
			await workspace.refresh(bookId);
			toast.success('Chapter detection complete');
		} catch (e) {
			toast.error(e instanceof Error ? e.message : 'Chapter detection failed');
		} finally {
			running = false;
		}
	}
</script>

<Dialog.Root bind:open {onOpenChange}>
	<Dialog.Content class="max-h-[88vh] max-w-lg overflow-y-auto" showCloseButton>
		<Dialog.Header>
			<Dialog.Title class="flex items-center gap-2"><Play class="size-4" />Run</Dialog.Title>
			<Dialog.Description>Pick an algorithm, set its options, and run it.</Dialog.Description>
		</Dialog.Header>

		<!-- Algorithm switch -->
		<div class="flex gap-1 rounded-lg border bg-muted/40 p-0.5">
			<button
				type="button"
				class="flex flex-1 items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium transition-colors {algo ===
				'auto'
					? 'bg-background shadow-sm'
					: 'text-muted-foreground hover:bg-background/50'}"
				onclick={() => (algo = 'auto')}
			>
				<Sparkles class="size-3.5" />Auto-detect cuts
			</button>
			<button
				type="button"
				class="flex flex-1 items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium transition-colors {algo ===
				'chapters'
					? 'bg-background shadow-sm'
					: 'text-muted-foreground hover:bg-background/50'}"
				onclick={() => (algo = 'chapters')}
			>
				<Network class="size-3.5" />Detect chapters
			</button>
		</div>

		<div class="space-y-4 py-3">
			{#if algo === 'auto'}
				{#if reviewing}
					<!-- Proposed-layer review -->
					<div class="rounded-xl border border-amber-400/40 bg-amber-300/5 p-4">
						<p class="text-sm font-medium">{proposed.length} cuts proposed</p>
						<p class="mt-0.5 text-xs text-muted-foreground">
							Shown as amber ghosts on the canvas. Accept to commit (one undoable batch) or reject to discard.
						</p>
						<div class="mt-3 flex flex-wrap gap-2">
							<Button size="sm" class="gap-1.5" onclick={() => acceptProposed('recommended')} disabled={running}>
								{#if running}<Loader2 class="size-3.5 animate-spin" />{:else}<Check class="size-3.5" />{/if}
								Accept recommended
							</Button>
							<Button size="sm" variant="outline" class="gap-1.5" onclick={() => acceptProposed('all')} disabled={running}>
								<Check class="size-3.5" />Accept all
							</Button>
							<Button size="sm" variant="ghost" class="gap-1.5 text-destructive" onclick={rejectProposed} disabled={running}>
								<X class="size-3.5" />Reject
							</Button>
						</div>
					</div>
				{:else}
					<div class="space-y-2">
						{#each autoToggles as t (t.key)}
							<label class="flex cursor-pointer items-start gap-2.5 rounded-lg border p-2.5 hover:bg-muted/40">
								<input
									type="checkbox"
									class="mt-0.5 size-4 accent-primary"
									checked={t.get()}
									onchange={(e) => t.set((e.currentTarget as HTMLInputElement).checked)}
								/>
								<span class="min-w-0">
									<span class="block text-sm font-medium">{t.label}</span>
									<span class="block text-xs text-muted-foreground">{t.hint}</span>
								</span>
							</label>
						{/each}
						{#if $chapterList.length > 0}
							<label class="flex cursor-pointer items-center gap-2.5 rounded-lg border p-2.5 hover:bg-muted/40">
								<input type="checkbox" class="size-4 accent-primary" bind:checked={useAnchors} />
								<span class="text-sm">Anchor to {$chapterList.length} detected chapter headings</span>
							</label>
						{/if}
						<Button class="w-full gap-2" onclick={runAuto} disabled={running}>
							{#if running}<Loader2 class="size-4 animate-spin" />{:else}<Sparkles class="size-4" />{/if}
							Generate proposed cuts
						</Button>
						<p class="text-center text-[11px] text-muted-foreground">
							Need heading anchors, learned models, or CV cards? The standalone Auto-Cutter still has those
							until they land here.
						</p>
					</div>
				{/if}
			{:else}
				<!-- Chapter detection -->
				<div class="space-y-3">
					<div class="space-y-1.5">
						<Label>Detection mode</Label>
						<div class="grid grid-cols-3 gap-2">
							{#each detectModes as m (m.value)}
								<button
									type="button"
									class="rounded-lg border px-2 py-1.5 text-xs font-medium transition-colors {detectMode ===
									m.value
										? 'border-primary bg-primary/5'
										: 'hover:bg-muted/50'}"
									onclick={() => (detectMode = m.value)}
								>
									{m.label}
								</button>
							{/each}
						</div>
					</div>

					{#if detectMode === 'markdown'}
						<div class="space-y-1.5">
							<Label for="run-md">Markdown outline</Label>
							<Textarea
								id="run-md"
								bind:value={markdownText}
								placeholder={'# Chapter 1\n## Section 1.1\n# Chapter 2'}
								class="h-32 font-mono text-xs"
							/>
						</div>
					{/if}

					<label class="flex cursor-pointer items-center gap-2 text-xs">
						<input type="checkbox" class="size-4 accent-primary" bind:checked={forceRedetect} />
						Force re-detect (ignore cached results)
					</label>

					<Button
						class="w-full gap-2"
						onclick={runDetect}
						disabled={running || (detectMode === 'markdown' && !markdownText.trim())}
					>
						{#if running}<Loader2 class="size-4 animate-spin" />{:else}<Network class="size-4" />{/if}
						Detect chapters
					</Button>
				</div>
			{/if}
		</div>
	</Dialog.Content>
</Dialog.Root>
