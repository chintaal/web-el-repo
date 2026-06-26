<script lang="ts">
	import { apiClient } from '$lib/api/client';
	import type { DIParseResponse, DITopicNode, DIRawBlock } from '$lib/api/types';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as Alert from '$lib/components/ui/alert/index.js';
	import * as Card from '$lib/components/ui/card/index.js';
	import * as Tabs from '$lib/components/ui/tabs/index.js';
	import UploadCloud from '@lucide/svelte/icons/upload-cloud';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import AlertTriangle from '@lucide/svelte/icons/alert-triangle';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import FileText from '@lucide/svelte/icons/file-text';
	import Download from '@lucide/svelte/icons/download';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import {
		Empty,
		EmptyHeader,
		EmptyMedia,
		EmptyTitle,
		EmptyDescription
	} from '$lib/components/ui/empty/index.js';
	import { a11y } from '$lib/design/motion';
	import { cn } from '$lib/utils.js';

	let file = $state<File | null>(null);
	let dragActive = $state(false);
	let isParsing = $state(false);
	let parseError = $state('');
	let result = $state<DIParseResponse | null>(null);
	let activeTab = $state('fused');
	// Per-engine view toggle: 'tree' shows the topic tree, 'raw' shows all raw blocks
	let engineView = $state<Record<string, 'tree' | 'raw'>>({});

	// Per-tab collapse state keyed by `tab:nodeId`
	let collapsed = $state(new Set<string>());

	function toggleKey(tab: string, id: string) {
		const key = `${tab}:${id}`;
		collapsed = new Set(
			collapsed.has(key)
				? [...collapsed].filter((x) => x !== key)
				: [...collapsed, key]
		);
	}

	function handleDrop(e: DragEvent) {
		e.preventDefault();
		dragActive = false;
		const f = e.dataTransfer?.files?.[0];
		if (f?.name.toLowerCase().endsWith('.pdf')) file = f;
	}

	function handleFileInput(e: Event) {
		const input = e.currentTarget as HTMLInputElement;
		const f = input.files?.[0];
		if (f) file = f;
	}

	async function parse() {
		if (!file) return;
		isParsing = true;
		parseError = '';
		result = null;
		collapsed = new Set();
		activeTab = 'fused';
		engineView = {};
		try {
			const parsed = await apiClient.parsePdf(file);
			console.info('[di-parser] parse response debug', {
				parsers_used: parsed.document.parsers_used,
				tree_engines: Object.keys(parsed.per_engine_topic_trees ?? {}),
				block_engines: Object.keys(parsed.per_engine_blocks ?? {})
			});
			result = parsed;
		} catch (err: unknown) {
			parseError = err instanceof Error ? err.message : 'Parse failed';
		} finally {
			isParsing = false;
		}
	}

	function levelColor(level: number): string {
		const colors = [
			'text-primary',
			'text-info',
			'text-success',
			'text-warning-foreground',
			'text-muted-foreground',
		];
		return colors[Math.min(level, colors.length - 1)];
	}

	function confidenceBadge(c: number): string {
		if (c >= 0.8) return 'bg-success/15 text-success';
		if (c >= 0.5) return 'bg-warning/15 text-warning-foreground';
		return 'bg-destructive/15 text-destructive';
	}

	function kindBadge(kind: string): string {
		switch (kind) {
			case 'heading':    return 'bg-primary/15 text-primary';
			case 'paragraph':  return 'bg-muted text-muted-foreground';
			case 'list_item':  return 'bg-info/15 text-info';
			case 'caption':    return 'bg-success/15 text-success';
			case 'image':      return 'bg-warning/15 text-warning-foreground';
			case 'table':      return 'bg-warning/15 text-warning-foreground';
			case 'formula':    return 'bg-destructive/15 text-destructive';
			case 'footnote':   return 'bg-muted text-muted-foreground';
			case 'header':
			case 'footer':     return 'bg-muted/80 text-muted-foreground';
			default:           return 'bg-muted text-muted-foreground';
		}
	}

	function downloadJson(data: unknown, filename: string) {
		const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = filename;
		a.click();
		URL.revokeObjectURL(url);
	}

	function downloadText(data: string, filename: string, mime = 'text/markdown') {
		const blob = new Blob([data], { type: mime });
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = filename;
		a.click();
		URL.revokeObjectURL(url);
	}

	function downloadEngineTree(engine: string) {
		if (!result) return;
		const tree = result.per_engine_topic_trees[engine] ?? [];
		const blocks = result.per_engine_blocks[engine] ?? [];
		const baseName = file?.name.replace(/\.pdf$/i, '') ?? 'document';
		downloadJson({ engine, document: result.document, topic_tree: tree, raw_blocks: blocks }, `${baseName}_${engine}.json`);
	}

	function downloadRawParserOutput(parser: 'docling' | 'mineru') {
		if (!result) return;
		const tree = result.per_engine_topic_trees[parser];
		const blocks = result.per_engine_blocks[parser];
		if (!tree || !blocks) return;
		const baseName = file?.name.replace(/\.pdf$/i, '') ?? 'document';
		downloadJson(
			{ engine: parser, document: result.document, topic_tree: tree, raw_blocks: blocks },
			`${baseName}_${parser}.json`
		);
	}

	function downloadRawDirectPayload(parser: 'docling' | 'mineru') {
		if (!result) return;
		const payload = result.raw_parser_payloads?.[parser];
		if (!payload) return;
		const baseName = file?.name.replace(/\.pdf$/i, '') ?? 'document';
		downloadJson(payload, `${baseName}_${parser}_raw_direct.json`);
	}

	function downloadRawMarkdown(parser: 'docling' | 'mineru') {
		if (!result) return;
		const md = result.raw_parser_markdown?.[parser];
		if (!md) return;
		const baseName = file?.name.replace(/\.pdf$/i, '') ?? 'document';
		downloadText(md, `${baseName}_${parser}_raw.md`);
	}

	function downloadProcessedMarkdown(parser: 'docling' | 'mineru') {
		if (!result) return;
		const md = result.processed_markdown?.[parser];
		if (!md) return;
		const baseName = file?.name.replace(/\.pdf$/i, '') ?? 'document';
		downloadText(md, `${baseName}_${parser}_processed.md`);
	}

	function downloadFused() {
		if (!result) return;
		const baseName = file?.name.replace(/\.pdf$/i, '') ?? 'document';
		downloadJson(result, `${baseName}_fused.json`);
	}

	// Derive sorted list of per-engine tabs from the result
	const engineTabs = $derived(
		result ? Object.keys(result.per_engine_topic_trees).sort() : []
	);
	const doclingAvailable = $derived(Boolean(result?.per_engine_topic_trees.docling && result?.per_engine_blocks.docling));
	const mineruAvailable = $derived(Boolean(result?.per_engine_topic_trees.mineru && result?.per_engine_blocks.mineru));
	const doclingRawDirectAvailable = $derived(Boolean(result?.raw_parser_payloads?.docling));
	const mineruRawDirectAvailable = $derived(Boolean(result?.raw_parser_payloads?.mineru));
	const doclingRawMarkdownAvailable = $derived(Boolean(result?.raw_parser_markdown?.docling));
	const mineruRawMarkdownAvailable = $derived(Boolean(result?.raw_parser_markdown?.mineru));
	const doclingProcessedMarkdownAvailable = $derived(Boolean(result?.processed_markdown?.docling));
	const mineruProcessedMarkdownAvailable = $derived(Boolean(result?.processed_markdown?.mineru));
</script>

<div class="mx-auto max-w-4xl space-y-6 p-6">
	<!-- Header -->
	<div>
		<h1 class="text-2xl font-bold tracking-tight">Document Parser</h1>
		<p class="text-sm text-muted-foreground mt-1">
			Upload a PDF — Docling and MinerU parse it independently, then results are fused.
		</p>
	</div>

	<!-- Upload card -->
	<Card.Root>
		<Card.Content class="pt-6">
			<label
				class="flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-10 cursor-pointer transition-colors
					{dragActive ? 'border-primary bg-primary/5' : 'border-border hover:border-primary/50 hover:bg-muted/30'}"
				ondragover={(e) => { e.preventDefault(); dragActive = true; }}
				ondragleave={() => { dragActive = false; }}
				ondrop={handleDrop}
			>
				<input type="file" accept=".pdf" class="sr-only" onchange={handleFileInput} />
				<UploadCloud class="h-10 w-10 text-muted-foreground" />
				{#if file}
					<div class="text-center">
						<p class="font-medium text-sm">{file.name}</p>
						<p class="text-xs text-muted-foreground">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
					</div>
				{:else}
					<div class="text-center">
						<p class="text-sm font-medium">Drop a PDF here or click to browse</p>
						<p class="text-xs text-muted-foreground">Max 200 MB</p>
					</div>
				{/if}
			</label>

			<div class="mt-4 flex justify-end">
				<Button onclick={parse} disabled={!file || isParsing} class="gap-2">
					{#if isParsing}
						<Loader2 class="h-4 w-4 animate-spin" />
						Parsing…
					{:else}
						<FileText class="h-4 w-4" />
						Parse PDF
					{/if}
				</Button>
			</div>
		</Card.Content>
	</Card.Root>

	<!-- Error -->
	{#if parseError}
		<Alert.Root variant="destructive">
			<AlertTriangle class="h-4 w-4" />
			<Alert.Description>{parseError}</Alert.Description>
		</Alert.Root>
	{/if}

	<!-- Results -->
	{#if isParsing}
		<Card.Root aria-busy="true" aria-label="Parsing document">
			<Card.Header class="pb-3">
				<Skeleton class="h-5 w-40" />
			</Card.Header>
			<Card.Content class="space-y-3">
				<Skeleton class="h-24 w-full rounded-lg" />
				<Skeleton class="h-48 w-full rounded-lg" />
				<Skeleton class="h-32 w-full rounded-lg" />
			</Card.Content>
		</Card.Root>
	{:else if result}
		{#if !result.strict_mode_ok}
			<Alert.Root variant="destructive">
				<AlertTriangle class="h-4 w-4" />
				<Alert.Description>
					<div class="space-y-1">
						<p class="font-medium">Strict parser mode is incomplete.</p>
						<p>
							Required parsers: {result.required_parsers.join(', ')}.
							Returned parsers: {result.document.parsers_used.join(', ') || 'none'}.
						</p>
						{#if (result.missing.parsers_used?.length ?? 0) > 0}
							<p>Missing in <code>parsers_used</code>: {result.missing.parsers_used?.join(', ')}</p>
						{/if}
						{#if (result.missing.per_engine_topic_trees?.length ?? 0) > 0}
							<p>Missing trees: {result.missing.per_engine_topic_trees?.join(', ')}</p>
						{/if}
						{#if (result.missing.per_engine_blocks?.length ?? 0) > 0}
							<p>Missing blocks: {result.missing.per_engine_blocks?.join(', ')}</p>
						{/if}
						{#if Object.keys(result.parser_engine_errors ?? {}).length > 0}
							<p class="pt-1">Parser errors:</p>
							<ul class="list-disc pl-5">
								{#each Object.entries(result.parser_engine_errors) as [engine, err]}
									<li><code>{engine}</code>: {err}</li>
								{/each}
							</ul>
						{/if}
					</div>
				</Alert.Description>
			</Alert.Root>
		{/if}

		<!-- Document metadata -->
		<Card.Root>
			<Card.Header class="pb-3">
				<div class="flex items-center justify-between">
					<Card.Title class="text-base">Document info</Card.Title>
					<Button variant="outline" size="sm" onclick={downloadFused} class="gap-1.5">
						<Download class="h-3.5 w-3.5" />
						Download full JSON
					</Button>
				</div>
			</Card.Header>
			<Card.Content>
				<dl class="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-4">
					<div>
						<dt class="text-xs text-muted-foreground">Pages</dt>
						<dd class="font-semibold">{result.document.page_count}</dd>
					</div>
					<div>
						<dt class="text-xs text-muted-foreground">Parsers used</dt>
						<dd class="font-semibold">{result.document.parsers_used.join(', ') || '—'}</dd>
					</div>
					<div>
						<dt class="text-xs text-muted-foreground">OCR</dt>
						<dd class="font-semibold">{result.document.ocr_used ? 'Yes' : 'No'}</dd>
					</div>
					<div>
						<dt class="text-xs text-muted-foreground">Elapsed</dt>
						<dd class="font-semibold">{Math.round(result.document.elapsed_ms)} ms</dd>
					</div>
				</dl>
				<div class="mt-3 space-y-1 text-xs text-muted-foreground">
					<p>Debug parsers_used: {result.document.parsers_used.join(', ') || 'none'}</p>
					<p>Debug tree engines: {Object.keys(result.per_engine_topic_trees).join(', ') || 'none'}</p>
					<p>Debug block engines: {Object.keys(result.per_engine_blocks).join(', ') || 'none'}</p>
				</div>
				{#if result.document.is_likely_scanned}
					<p class="mt-3 text-xs text-warning-foreground">
						⚠ Scanned / image-only PDF detected — OCR was used.
					</p>
				{/if}
			</Card.Content>
		</Card.Root>

		<!-- Per-engine + fused topic trees in tabs -->
		<Tabs.Root bind:value={activeTab}>
			<div class="flex items-center justify-between gap-4">
				<Tabs.List>
					<Tabs.Trigger value="fused">Fused</Tabs.Trigger>
					{#each engineTabs as engine (engine)}
						<Tabs.Trigger value={engine}>{engine}</Tabs.Trigger>
					{/each}
					<Tabs.Trigger value="cuts">Chapter cuts</Tabs.Trigger>
				</Tabs.List>

				<div class="flex items-center gap-2 flex-wrap justify-end">
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadRawParserOutput('docling')}
						class="gap-1.5 shrink-0"
						disabled={!doclingAvailable}
						title={doclingAvailable ? 'Download exact docling output' : 'Docling output not present in this response'}
					>
						<Download class="h-3.5 w-3.5" />
						Download Docling raw
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadRawParserOutput('mineru')}
						class="gap-1.5 shrink-0"
						disabled={!mineruAvailable}
						title={mineruAvailable ? 'Download exact mineru output' : 'MinerU output not present in this response'}
					>
						<Download class="h-3.5 w-3.5" />
						Download MinerU raw
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadRawDirectPayload('docling')}
						class="gap-1.5 shrink-0"
						disabled={!doclingRawDirectAvailable}
						title="Direct unprocessed payload from docling-serve"
					>
						<Download class="h-3.5 w-3.5" />
						Docling docker raw
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadRawDirectPayload('mineru')}
						class="gap-1.5 shrink-0"
						disabled={!mineruRawDirectAvailable}
						title="Direct unprocessed payload from mineru-api"
					>
						<Download class="h-3.5 w-3.5" />
						MinerU docker raw
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadRawMarkdown('docling')}
						class="gap-1.5 shrink-0"
						disabled={!doclingRawMarkdownAvailable}
						title="Direct markdown emitted by docling-serve"
					>
						<Download class="h-3.5 w-3.5" />
						Docling raw md
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadRawMarkdown('mineru')}
						class="gap-1.5 shrink-0"
						disabled={!mineruRawMarkdownAvailable}
						title="Direct markdown emitted by mineru-api"
					>
						<Download class="h-3.5 w-3.5" />
						MinerU raw md
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadProcessedMarkdown('docling')}
						class="gap-1.5 shrink-0"
						disabled={!doclingProcessedMarkdownAvailable}
						title="Markdown synthesized from normalized docling blocks"
					>
						<Download class="h-3.5 w-3.5" />
						Docling processed md
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => downloadProcessedMarkdown('mineru')}
						class="gap-1.5 shrink-0"
						disabled={!mineruProcessedMarkdownAvailable}
						title="Markdown synthesized from normalized mineru blocks"
					>
						<Download class="h-3.5 w-3.5" />
						MinerU processed md
					</Button>
				</div>
			</div>

			<!-- Fused tree -->
			<Tabs.Content value="fused">
				<Card.Root>
					<Card.Header class="pb-3">
						<div class="flex items-center justify-between">
							<Card.Title class="text-sm font-medium text-muted-foreground">Fused structure ({result.chapter_cuts.length} sections)</Card.Title>
						</div>
					</Card.Header>
					{#if result.topic_tree.length > 0}
						<Card.Content class="p-0">
							<div class="divide-y">
								{#each result.topic_tree as node (node.id)}
									{@render treeNode('fused', node, 0)}
								{/each}
							</div>
						</Card.Content>
					{:else}
						<Card.Content class="p-0">
							<Empty class="py-10">
								<EmptyHeader>
									<EmptyMedia variant="icon">
										<FileText class="h-5 w-5" />
									</EmptyMedia>
									<EmptyTitle>No heading structure detected</EmptyTitle>
									<EmptyDescription>This PDF may not contain recognizable headings.</EmptyDescription>
								</EmptyHeader>
							</Empty>
						</Card.Content>
					{/if}
				</Card.Root>
			</Tabs.Content>

			<!-- Per-engine trees + raw blocks -->
			{#each engineTabs as engine (engine)}
				<Tabs.Content value={engine}>
					{@const view = engineView[engine] ?? 'tree'}
					{@const nodes = result.per_engine_topic_trees[engine] ?? []}
					{@const blocks = result.per_engine_blocks[engine] ?? []}
					<Card.Root>
						<Card.Header class="pb-3">
							<div class="flex items-center justify-between gap-3">
								<Card.Title class="text-sm font-medium text-muted-foreground">
									{engine} — {view === 'tree'
										? `${nodes.length} top-level nodes`
										: `${blocks.length} raw blocks`}
								</Card.Title>
								<!-- View toggle -->
								<div class="flex rounded-md border text-xs font-medium overflow-hidden">
									<button
										type="button"
										class={cn(
											'px-3 py-1.5 transition-colors',
											view === 'tree' ? 'bg-primary text-primary-foreground' : 'hover:bg-muted/50',
											a11y.focusRing
										)}
										onclick={() => {
											engineView = { ...engineView, [engine]: 'tree' };
										}}
									>
										Topic tree
									</button>
									<button
										type="button"
										class={cn(
											'px-3 py-1.5 transition-colors border-l',
											view === 'raw' ? 'bg-primary text-primary-foreground' : 'hover:bg-muted/50',
											a11y.focusRing
										)}
										onclick={() => {
											engineView = { ...engineView, [engine]: 'raw' };
										}}
									>
										Raw blocks
									</button>
								</div>
							</div>
						</Card.Header>

						{#if view === 'tree'}
							{#if nodes.length > 0}
								<Card.Content class="p-0">
									<div class="divide-y">
										{#each nodes as node (node.id)}
											{@render treeNode(engine, node, 0)}
										{/each}
									</div>
								</Card.Content>
							{:else}
								<Card.Content class="p-0">
									<Empty class="py-10">
										<EmptyHeader>
											<EmptyTitle>{engine} produced no headings</EmptyTitle>
										</EmptyHeader>
									</Empty>
								</Card.Content>
							{/if}
						{:else}
							<!-- Raw blocks view -->
							{#if blocks.length > 0}
								<Card.Content class="p-0">
									<div class="divide-y text-sm">
										{#each blocks as block, i (i)}
											<div class="flex items-start gap-3 px-4 py-2 hover:bg-muted/30">
												<span class="w-12 shrink-0 text-xs text-muted-foreground pt-0.5">p.{block.page}</span>
												<span class="shrink-0 rounded px-1.5 py-0.5 text-xs font-medium {kindBadge(block.kind)}">{block.kind}</span>
												{#if block.is_bold}
													<span class="shrink-0 rounded px-1.5 py-0.5 text-xs font-medium bg-muted text-foreground">bold</span>
												{/if}
												{#if block.font_size}
													<span class="shrink-0 text-xs text-muted-foreground pt-0.5">{block.font_size.toFixed(1)}pt</span>
												{/if}
												<span class="flex-1 min-w-0 text-sm leading-snug break-words">{block.text}</span>
											</div>
										{/each}
									</div>
								</Card.Content>
							{:else}
								<Card.Content class="p-0">
									<Empty class="py-10">
										<EmptyHeader>
											<EmptyTitle>{engine} produced no raw blocks</EmptyTitle>
										</EmptyHeader>
									</Empty>
								</Card.Content>
							{/if}
						{/if}
					</Card.Root>
				</Tabs.Content>
			{/each}

			<!-- Chapter cuts -->
			<Tabs.Content value="cuts">
				<Card.Root>
					<Card.Header class="pb-3">
						<Card.Title class="text-sm font-medium text-muted-foreground">{result.chapter_cuts.length} chapter cuts detected</Card.Title>
					</Card.Header>
					{#if result.chapter_cuts.length > 0}
						<Card.Content class="p-0">
							<div class="divide-y text-sm">
								{#each result.chapter_cuts as cut, i (i)}
									<div class="flex items-center gap-3 px-4 py-2.5">
										<span class="w-16 shrink-0 text-xs text-muted-foreground">
											p.{cut.start_page}{cut.end_page && cut.end_page !== cut.start_page ? `–${cut.end_page}` : ''}
										</span>
										<span class="flex-1 font-medium {levelColor(cut.level)}">{cut.heading}</span>
										<span class="shrink-0 rounded-full px-2 py-0.5 text-xs font-medium {confidenceBadge(cut.confidence)}">
											{(cut.confidence * 100).toFixed(0)}%
										</span>
									</div>
								{/each}
							</div>
						</Card.Content>
					{:else}
						<Card.Content class="p-0">
							<Empty class="py-10">
								<EmptyHeader>
									<EmptyTitle>No chapter cuts detected</EmptyTitle>
									<EmptyDescription>Try a document with clearer section headings.</EmptyDescription>
								</EmptyHeader>
							</Empty>
						</Card.Content>
					{/if}
				</Card.Root>
			</Tabs.Content>
		</Tabs.Root>
	{/if}
</div>

{#snippet treeNode(tab: string, node: DITopicNode, depth: number)}
	{@const key = `${tab}:${node.id}`}
	{@const indent = depth * 20}
	{@const hasChildren = node.children.length > 0}
	{@const isCollapsed = collapsed.has(key)}

	<div>
		<button
			type="button"
			class={cn(
				'flex w-full items-start gap-2 px-4 py-2.5 text-left transition-colors hover:bg-muted/40',
				depth === 0 ? 'bg-muted/20' : '',
				a11y.focusRing
			)}
			style="padding-left: {16 + indent}px"
			onclick={() => hasChildren && toggleKey(tab, node.id)}
			onkeydown={(e) => {
				if ((e.key === 'Enter' || e.key === ' ') && hasChildren) {
					e.preventDefault();
					toggleKey(tab, node.id);
				}
			}}
			aria-expanded={hasChildren ? !isCollapsed : undefined}
		>
			<span class="mt-0.5 flex-shrink-0 w-4 h-4 text-muted-foreground">
				{#if hasChildren}
					{#if isCollapsed}
						<ChevronRight class="h-4 w-4" />
					{:else}
						<ChevronDown class="h-4 w-4" />
					{/if}
				{/if}
			</span>

			<span class="flex-1 min-w-0">
				<span class="text-sm font-medium {levelColor(node.level)} truncate">
					{#if node.numbering}
						<span class="text-muted-foreground mr-1">{node.numbering}</span>
					{/if}
					{node.title}
				</span>
				<span class="ml-2 text-xs text-muted-foreground">
					p.{node.span_start.page}{node.span_end && node.span_end.page !== node.span_start.page ? `–${node.span_end.page}` : ''}
				</span>
			</span>

			<span class="flex-shrink-0 rounded-full px-2 py-0.5 text-xs font-medium {confidenceBadge(node.confidence)}">
				{(node.confidence * 100).toFixed(0)}%
			</span>
		</button>

		{#if hasChildren && !isCollapsed}
			{#each node.children as child (child.id)}
				{@render treeNode(tab, child, depth + 1)}
			{/each}
		{/if}
	</div>
{/snippet}
