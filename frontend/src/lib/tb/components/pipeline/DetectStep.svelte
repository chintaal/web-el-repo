<script lang="ts">
	/**
	 * Pipeline Step: Detect Chapters
	 *
	 * Identifies chapter boundaries from PDF index, markdown, or automatic detection.
	 * Reads from workspace store — only needs bookId as prop.
	 */
	import { apiClient } from '$lib/api/client';
	import type { DetectionMode, DICompareResponse } from '$lib/api/client';
	import { workspace } from '$lib/tb/stores/bookWorkspace';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Textarea } from '$lib/components/ui/textarea/index.js';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import FileJson from '@lucide/svelte/icons/file-json';
	import Zap from '@lucide/svelte/icons/zap';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';

	interface Props {
		bookId: number;
	}
	let { bookId }: Props = $props();

	let detectionMode = $state<DetectionMode>('legacy_index');
	let markdownText = $state('');
	let indexPdfFile = $state<File | null>(null);
	let markdownFile = $state<File | null>(null);
	let isDetecting = $state(false);
	let detectError = $state('');
	let compareError = $state('');
	let isComparing = $state(false);
	let compareResult = $state<DICompareResponse | null>(null);

	async function detectChapters() {
		isDetecting = true;
		detectError = '';
		try {
			if (detectionMode === 'legacy_index') {
				if (!indexPdfFile) {
					throw new Error('Please upload an Index PDF before running PDF Index detection.');
				}
				await apiClient.detectLegacyIndex(bookId, indexPdfFile, false);
			} else if (detectionMode === 'markdown') {
				if (markdownFile) {
					const text = await markdownFile.text();
					await apiClient.detectChapters(bookId, false, 'markdown', text);
				} else {
					await apiClient.detectChapters(bookId, false, 'markdown', markdownText);
				}
			} else {
				await apiClient.detectChapters(bookId, false, detectionMode);
			}
			await workspace.refresh(bookId);
			workspace.setStep('split');
		} catch (e: any) {
			detectError = e.message ?? 'Detection failed';
		} finally {
			isDetecting = false;
		}
	}

	async function compareEngines() {
		isComparing = true;
		compareError = '';
		try {
			compareResult = await apiClient.compareDocumentIntelligenceEngines(bookId);
		} catch (e: any) {
			compareError = e.message ?? 'Comparison failed';
		} finally {
			isComparing = false;
		}
	}
</script>

<div class="space-y-6">
	<!-- Step header -->
	<div class="flex items-start gap-4">
		<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
			<BookOpen class="h-5 w-5" />
		</div>
		<div>
			<h2 class="text-lg font-semibold tracking-tight">Detect Chapters</h2>
			<p class="mt-0.5 text-sm text-muted-foreground">
				Identify chapter boundaries in your book's PDF to begin processing.
			</p>
		</div>
	</div>

	<!-- Detection method selector -->
	<Card.Root>
		<Card.Content class="space-y-4 pt-5">
			<div class="grid grid-cols-3 gap-3">
				{#each [
					{ value: 'legacy_index', label: 'PDF Index', desc: 'Regex parse of TOC pages', icon: BookOpen },
					{ value: 'markdown', label: 'Markdown', desc: 'Paste or upload outline', icon: FileJson },
					{ value: 'auto', label: 'Auto', desc: 'Detect headings automatically', icon: Zap },
				] as mode (mode.value)}
					{@const Icon = mode.icon}
					<button
						class="rounded-xl border p-4 text-left transition-all {detectionMode === mode.value
							? 'border-primary bg-primary/5 shadow-sm shadow-primary/10'
							: 'hover:bg-muted/50 hover:border-border'}"
						onclick={() => (detectionMode = mode.value as DetectionMode)}
					>
						<Icon class="mb-2 h-5 w-5 {detectionMode === mode.value ? 'text-primary' : 'text-muted-foreground'}" />
						<div class="font-medium text-sm">{mode.label}</div>
						<div class="text-xs text-muted-foreground mt-0.5">{mode.desc}</div>
					</button>
				{/each}
			</div>

			{#if detectionMode === 'legacy_index'}
				<div class="space-y-2 pt-1">
					<Label>Index PDF</Label>
					<Input type="file" accept=".pdf" onchange={(e) => indexPdfFile = (e.target as HTMLInputElement).files?.[0] ?? null} />
					<p class="text-xs text-muted-foreground">Upload a helper PDF containing the book's table of contents. A regex parser extracts entries and maps them to physical pages.</p>
				</div>
			{:else if detectionMode === 'markdown'}
				<div class="space-y-2 pt-1">
					<Label>Markdown outline</Label>
					<Textarea
						rows={8}
						placeholder="# Chapter 1: Introduction&#10;## 1.1 Background&#10;# Chapter 2: Methods"
						bind:value={markdownText}
					/>
					<p class="text-xs text-muted-foreground">Or upload a .md file:</p>
					<Input type="file" accept=".md,.txt" onchange={(e) => markdownFile = (e.target as HTMLInputElement).files?.[0] ?? null} />
				</div>
			{/if}
		</Card.Content>
	</Card.Root>

	{#if detectError}
		<Alert.Root variant="destructive">
			<AlertTriangle class="h-4 w-4" />
			<Alert.Description>{detectError}</Alert.Description>
		</Alert.Root>
	{/if}

	<Card.Root>
		<Card.Content class="space-y-3 pt-5">
			<div class="flex items-center justify-between gap-3">
				<div>
					<h3 class="text-sm font-medium">DI parser audit (Docling vs MinerU)</h3>
					<p class="text-xs text-muted-foreground">
						Run the same PDF through both parsers and inspect heading agreement before production use.
					</p>
				</div>
				<Button variant="outline" onclick={compareEngines} disabled={isComparing} class="gap-2">
					{#if isComparing}<Loader2 class="h-4 w-4 animate-spin" />{/if}
					Run comparison
				</Button>
			</div>

			{#if compareError}
				<Alert.Root variant="destructive">
					<AlertTriangle class="h-4 w-4" />
					<Alert.Description>{compareError}</Alert.Description>
				</Alert.Root>
			{/if}

			{#if compareResult}
				<div class="grid grid-cols-2 gap-3 text-sm">
					<div class="rounded-lg border p-3">
						<div class="text-xs text-muted-foreground">Pages</div>
						<div class="text-lg font-semibold">{compareResult.document.page_count}</div>
					</div>
					<div class="rounded-lg border p-3">
						<div class="text-xs text-muted-foreground">Elapsed</div>
						<div class="text-lg font-semibold">{Math.round(compareResult.document.elapsed_ms)} ms</div>
					</div>
					<div class="rounded-lg border p-3">
						<div class="text-xs text-muted-foreground">Docling headings</div>
						<div class="text-lg font-semibold">{compareResult.headings_by_engine.docling?.length ?? 0}</div>
					</div>
					<div class="rounded-lg border p-3">
						<div class="text-xs text-muted-foreground">MinerU headings</div>
						<div class="text-lg font-semibold">{compareResult.headings_by_engine.mineru?.length ?? 0}</div>
					</div>
				</div>

				{#if Object.keys(compareResult.agreement).length > 0}
					<div class="rounded-lg border p-3">
						<div class="mb-2 text-xs font-medium text-muted-foreground">Agreement scores</div>
						{#each Object.entries(compareResult.agreement) as [pair, score] (pair)}
							<div class="flex items-center justify-between text-sm">
								<span>{pair.replace('__vs__', ' vs ')}</span>
								<span class="font-medium">{(score * 100).toFixed(1)}%</span>
							</div>
						{/each}
					</div>
				{/if}
			{/if}
		</Card.Content>
	</Card.Root>

	<!-- Action bar -->
	<div class="flex items-center gap-3">
		<Button onclick={detectChapters} disabled={isDetecting} class="gap-2">
			{#if isDetecting}<Loader2 class="h-4 w-4 animate-spin" />{/if}
			Detect Chapters
		</Button>
		{#if $workspace.tree.length > 0}
			<div class="flex-1"></div>
			<Button variant="ghost" onclick={() => workspace.setStep('split')} class="gap-1.5 text-muted-foreground">
				Already detected — continue <ChevronRight class="h-4 w-4" />
			</Button>
		{/if}
	</div>
</div>
