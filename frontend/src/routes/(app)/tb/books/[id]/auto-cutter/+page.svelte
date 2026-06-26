<script lang="ts">
	/**
	 * /books/[id]/auto-cutter — Book-scoped auto-cutter.
	 *
	 * Redirects to the standalone /auto-cutter/[id] for now since that page
	 * is 1500+ lines. When user navigates here, they get the full auto-cutter
	 * experience. The book sidebar and header are provided by the parent layout.
	 *
	 * TODO: Eventually merge the auto-cutter UI into this route once the
	 * component extraction is complete.
	 */
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { workspace } from '$lib/tb/stores/bookWorkspace';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import type { ChapterTreeNode, ProposedCut, HeadingAnchor, AcceptCutItem } from '$lib/api/client';
	import type { PageData } from './$types';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import Zap from '@lucide/svelte/icons/zap';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Check from '@lucide/svelte/icons/check';
	import X from '@lucide/svelte/icons/x';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
	import EyeOff from '@lucide/svelte/icons/eye-off';

	let { data } = $props<{ data: PageData }>();

	let bookId = $state(data.bookId);
	let book = $state(data.book);
	let headings = $state<ChapterTreeNode[]>(data.headings ?? []);

	onMount(async () => {
		if ((headings?.length ?? 0) === 0) {
			try {
				const headingsResponse = await apiClient.suggestHeadings(bookId);
				headings = headingsResponse.headings ?? [];
			} catch {
				// Keep this non-fatal; page can still operate with manual/advanced flow.
			}
		}
	});

	let generating = $state(false);
	let proposedCuts = $state<ProposedCut[]>([]);
	let acceptedIds = $state<Set<string>>(new Set());
	let rejectedIds = $state<Set<string>>(new Set());
	let saving = $state(false);
	let error = $state('');
	let savedCount = $state(0);

	let flatHeadings = $derived(flattenHeadings(headings));
	let excludedHeadingCount = $derived(flatHeadings.filter(h => h.excluded).length);
	let effectiveHeadings = $derived(
		flatHeadings.filter((heading) => !heading.excluded)
	);

	function flattenHeadings(nodes: ChapterTreeNode[]): ChapterTreeNode[] {
		const result: ChapterTreeNode[] = [];
		for (const n of nodes) {
			result.push(n);
			if (n.children?.length) result.push(...flattenHeadings(n.children));
		}
		return result;
	}

	async function generateCuts() {
		generating = true;
		error = '';
		try {
			// Build anchors from the current in-scope, non-excluded headings.
			const anchors: HeadingAnchor[] = effectiveHeadings.map((h) => ({
				chapter_id: h.id,
				title: h.title,
				page_number: h.start_page,
				y_position: 0,
				level: h.level,
				heading_path: h.title
			}));

			if (anchors.length === 0) {
				error = 'No headings available to generate cuts from';
				return;
			}

			const result = await apiClient.generateAutoCuts(bookId, anchors, {
				useTwoStageCuts: true,
				useReliablePipeline: true,
			});
			proposedCuts = result.cuts ?? [];
			// Auto-accept all
			acceptedIds = new Set(proposedCuts.map((c) => c.temp_id));
		} catch (e: any) {
			error = e.message ?? 'Generation failed';
		} finally {
			generating = false;
		}
	}

	async function saveAccepted() {
		if (acceptedIds.size === 0) return;
		saving = true;
		error = '';
		try {
			const items: AcceptCutItem[] = proposedCuts
				.filter((c) => acceptedIds.has(c.temp_id))
				.map((c) => ({
					temp_id: c.temp_id,
					page_number: c.page_number,
					x: c.x,
					y: c.y,
					width: c.width,
					height: c.height,
					section_type: c.section_type,
					section_order: c.section_order ?? 0,
					heading_path: c.heading_path ?? ''
				}));

			const result = await apiClient.acceptAutoCuts(bookId, items);
			savedCount = result.cuts_created;
			await workspace.refresh(bookId);
			toast.success(`${result.cuts_created} cuts saved`);
		} catch (e: any) {
			error = e.message ?? 'Save failed';
		} finally {
			saving = false;
		}
	}

	function toggleCut(id: string) {
		if (acceptedIds.has(id)) {
			const next = new Set(acceptedIds);
			next.delete(id);
			acceptedIds = next;
			rejectedIds = new Set([...rejectedIds, id]);
		} else {
			const next = new Set(rejectedIds);
			next.delete(id);
			rejectedIds = next;
			acceptedIds = new Set([...acceptedIds, id]);
		}
	}
</script>

<main class="mx-auto max-w-5xl px-6 py-8">
	<div class="space-y-6">
		<div class="flex items-center justify-between">
			<div>
				<h2 class="text-xl font-semibold">Auto-Cutter</h2>
				<p class="mt-1 text-sm text-muted-foreground">
					Uses the same <strong class="font-medium text-foreground">reliable segmentation</strong> as the advanced workspace: chapter-aware anchors, semantic two-stage cuts, figure cards, and cleaned boilerplate when your chapter tree is set up.
				</p>
			</div>
			<Button variant="outline" onclick={() => goto(`/tb/auto-cutter/${bookId}`)} class="gap-2">
				<ExternalLink class="h-4 w-4" />
				Advanced Auto-Cutter
			</Button>
		</div>

		{#if error}
			<Alert.Root variant="destructive">
				<AlertTriangle class="h-4 w-4" />
				<Alert.Description>{error}</Alert.Description>
			</Alert.Root>
		{/if}

		<!-- Scope Control -->
		<Card.Root>
			<Card.Header class="pb-3">
				<Card.Title class="text-base">Processing Scope</Card.Title>
			</Card.Header>
			<Card.Content>
				<div class="flex items-center gap-3">
					<span class="text-sm text-muted-foreground">Generate cuts for:</span>
					<div class="flex gap-2">
						<button
							class="rounded-lg border px-3 py-1.5 text-sm border-primary bg-primary/5 text-primary font-medium"
						>
							Included chapters ({effectiveHeadings.length}{excludedHeadingCount > 0 ? ` in scope, ${excludedHeadingCount} excluded overall` : ''})
						</button>
					</div>
				</div>
			</Card.Content>
		</Card.Root>

		<!-- Headings Summary -->
		<Card.Root class="bg-muted/30">
			<Card.Content class="flex items-center gap-6 py-4">
				<div class="text-center">
					<div class="text-2xl font-bold">{effectiveHeadings.length}</div>
					<div class="text-xs text-muted-foreground">Headings in scope</div>
				</div>
				<div class="text-center">
					<div class="text-2xl font-bold">{proposedCuts.length}</div>
					<div class="text-xs text-muted-foreground">Proposed cuts</div>
				</div>
				<div class="text-center">
					<div class="text-2xl font-bold">{acceptedIds.size}</div>
					<div class="text-xs text-muted-foreground">Accepted</div>
				</div>
				{#if excludedHeadingCount > 0}
					<div class="text-center">
						<div class="text-2xl font-bold text-destructive/60">{excludedHeadingCount}</div>
						<div class="text-xs text-muted-foreground">Excluded</div>
					</div>
				{/if}
				{#if savedCount > 0}
					<div class="text-center">
						<div class="text-2xl font-bold text-success">{savedCount}</div>
						<div class="text-xs text-muted-foreground">Saved</div>
					</div>
				{/if}
			</Card.Content>
		</Card.Root>

		<!-- Generate Action -->
		<div class="flex gap-3">
			<Button onclick={generateCuts} disabled={generating} class="gap-2">
				{#if generating}
					<Loader2 class="h-4 w-4 animate-spin" />
				{:else}
					<Sparkles class="h-4 w-4" />
				{/if}
				Generate Cuts
			</Button>
			{#if proposedCuts.length > 0}
				<Button onclick={saveAccepted} disabled={saving || acceptedIds.size === 0} variant="outline" class="gap-2">
					{#if saving}<Loader2 class="h-4 w-4 animate-spin" />{/if}
					Save {acceptedIds.size} Accepted Cuts
				</Button>
			{/if}
		</div>

		<!-- Proposed Cuts List -->
		{#if proposedCuts.length > 0}
			<div class="space-y-2">
				<h3 class="text-sm font-semibold">Proposed Cuts</h3>
				{#each proposedCuts as cut (cut.temp_id)}
					{@const isAccepted = acceptedIds.has(cut.temp_id)}
					{@const isRejected = rejectedIds.has(cut.temp_id)}
					<div
						class="flex items-center gap-3 rounded-lg border px-4 py-3 transition-colors
							{isRejected ? 'opacity-40' : isAccepted ? 'border-success/30 bg-success/5' : ''}"
					>
						<button
							class="shrink-0 rounded-full p-1 transition-colors {isAccepted
								? 'bg-success/20 text-success'
								: 'bg-muted text-muted-foreground hover:bg-destructive/20 hover:text-destructive'}"
							onclick={() => toggleCut(cut.temp_id)}
						>
							{#if isAccepted}
								<Check class="size-4" />
							{:else}
								<X class="size-4" />
							{/if}
						</button>
						<div class="min-w-0 flex-1">
							<div class="flex items-center gap-2">
								<Badge variant="outline" class="text-[10px]">{cut.section_type}</Badge>
								<span class="text-xs text-muted-foreground">Page {cut.page_number}</span>
							</div>
						</div>
						<span class="shrink-0 text-xs text-muted-foreground">
							{cut.width.toFixed(0)}×{cut.height.toFixed(0)}
						</span>
					</div>
				{/each}
			</div>
		{/if}

		{#if savedCount > 0}
			<Alert.Root>
				<CheckCircle2 class="h-4 w-4" />
				<Alert.Description>
					{savedCount} cuts saved! Go to <button class="text-primary underline" onclick={() => goto(`/tb/books/${bookId}`)}>Pipeline</button> to continue.
				</Alert.Description>
			</Alert.Root>
		{/if}
	</div>
</main>
