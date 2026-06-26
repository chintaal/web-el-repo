<script lang="ts">
	/**
	 * CutEditor — right panel editor for the selected cut.
	 *
	 * Features:
	 * - Section type picker (front/back/exclude)
	 * - front_text / back_text textareas with auto-save debounce
	 * - Label input, tags pill input, card_type selector
	 * - Whitespace cleanup, duplicate, split, delete buttons
	 * - Smart warnings (oversized, weak front, etc.)
	 */
	import type { Cut } from '$lib/api/types';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Textarea } from '$lib/components/ui/textarea/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import * as Tooltip from '$lib/components/ui/tooltip/index.js';
	import Copy from '@lucide/svelte/icons/copy';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import X from '@lucide/svelte/icons/x';

	interface Props {
		cut: Cut | null;
		onUpdateCut?: (cutId: number, updates: Partial<Cut>) => void;
		onDeleteCut?: (cutId: number) => void;
		onDuplicateCut?: (cut: Cut) => void;
		onSplitCut?: (cut: Cut) => void;
		onClose?: () => void;
	}

	let {
		cut,
		onUpdateCut,
		onDeleteCut,
		onDuplicateCut,
		onSplitCut,
		onClose,
	}: Props = $props();

	// Local editing state (buffered to avoid saves on every keystroke)
	let localFrontText = $state('');
	let localBackText = $state('');
	let localLabel = $state('');
	let localTags = $state('');
	let saveTimer: ReturnType<typeof setTimeout> | null = null;

	// Sync local state from cut prop
	$effect(() => {
		if (cut) {
			localFrontText = cut.front_text ?? '';
			localBackText = cut.back_text ?? '';
			localLabel = cut.label ?? '';
			localTags = cut.tags ?? '';
		}
	});

	function scheduleAutoSave(field: string, value: string) {
		if (saveTimer) clearTimeout(saveTimer);
		saveTimer = setTimeout(() => {
			if (cut) {
				onUpdateCut?.(cut.id, { [field]: value });
			}
		}, 800);
	}

	function handleFrontTextInput(e: Event) {
		localFrontText = (e.target as HTMLTextAreaElement).value;
		scheduleAutoSave('front_text', localFrontText);
	}

	function handleBackTextInput(e: Event) {
		localBackText = (e.target as HTMLTextAreaElement).value;
		scheduleAutoSave('back_text', localBackText);
	}

	function handleLabelInput(e: Event) {
		localLabel = (e.target as HTMLInputElement).value;
		scheduleAutoSave('label', localLabel);
	}

	function handleTagsInput(e: Event) {
		localTags = (e.target as HTMLInputElement).value;
		scheduleAutoSave('tags', localTags);
	}

	function setType(type: 'front' | 'back' | 'exclude') {
		if (cut) onUpdateCut?.(cut.id, { section_type: type });
	}

	function cleanupWhitespace() {
		if (!cut) return;
		const cleaned = {
			front_text: localFrontText.replace(/\s+/g, ' ').trim(),
			back_text: localBackText.replace(/\s+/g, ' ').trim(),
		};
		localFrontText = cleaned.front_text;
		localBackText = cleaned.back_text;
		onUpdateCut?.(cut.id, cleaned);
	}

	// Smart warnings
	let warnings = $derived.by(() => {
		if (!cut) return [];
		const w: string[] = [];
		if (localFrontText.length > 500) w.push('Front text is very long (>500 chars)');
		if (localBackText.length > 500) w.push('Back text is very long (>500 chars)');
		if (localFrontText && !localFrontText.trim().endsWith('?') && cut.section_type === 'front') {
			w.push('Front text doesn\'t end with "?" — consider rephrasing as a question');
		}
		return w;
	});

	const typeButtons: { type: 'front' | 'back' | 'exclude'; label: string; shortcut: string }[] = [
		{ type: 'front', label: 'Question', shortcut: 'Q' },
		{ type: 'back', label: 'Answer', shortcut: 'A' },
		{ type: 'exclude', label: 'Exclude', shortcut: 'E' },
	];

	const typeActiveClass: Record<string, string> = {
		front: 'bg-primary text-primary-foreground border-primary shadow-sm',
		back: 'bg-success text-success-foreground border-success shadow-sm',
		exclude: 'bg-destructive text-destructive-foreground border-destructive shadow-sm',
	};
</script>

{#if !cut}
	<div class="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
		<div class="flex size-12 items-center justify-center rounded-2xl bg-muted">
			<Scissors class="size-5 text-muted-foreground/50" />
		</div>
		<div>
			<p class="text-sm font-medium text-foreground/70">No cut selected</p>
			<p class="mt-0.5 text-[11px] text-muted-foreground/60">Click a highlighted region on the PDF</p>
		</div>
	</div>
{:else}
	<div class="flex h-full flex-col">
		<!-- Sticky header -->
		<div class="flex-shrink-0 border-b px-4 py-3">
			<div class="flex items-center justify-between mb-3">
				<h2 class="text-xs font-bold uppercase tracking-wider text-muted-foreground">Edit Cut</h2>
				<button
					type="button"
					class="text-muted-foreground hover:text-foreground transition-colors"
					onclick={onClose}
				>
					<X class="size-4" />
				</button>
			</div>

			<!-- Section type picker -->
			<div class="grid grid-cols-3 gap-1.5">
				{#each typeButtons as btn}
					<button
						type="button"
						class="rounded-md border px-2 py-1.5 text-xs font-medium transition-all
							{cut.section_type === btn.type
								? typeActiveClass[btn.type]
								: 'border-border text-muted-foreground hover:bg-muted'}"
						onclick={() => setType(btn.type)}
					>
						{btn.label}
						<kbd class="ml-1 text-[9px] opacity-60">{btn.shortcut}</kbd>
					</button>
				{/each}
			</div>
		</div>

		<!-- Scrollable editor body -->
		<div class="flex-1 overflow-y-auto px-4 py-3 space-y-4 scrollbar-thin scrollbar-thumb-muted-foreground/20 scrollbar-track-transparent">
			{#if cut.section_type !== 'exclude'}
				<!-- Front text -->
				<div class="space-y-1.5">
					<Label class="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
						Front (Question)
					</Label>
					<textarea
						value={localFrontText}
						oninput={handleFrontTextInput}
						placeholder="Enter the question or prompt..."
						rows={3}
						class="w-full resize-none rounded-md border bg-background px-3 py-2 text-sm placeholder:text-muted-foreground/50 focus:outline-none focus:ring-1 focus:ring-primary/40"
					></textarea>
				</div>

				<!-- Back text -->
				<div class="space-y-1.5">
					<Label class="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
						Back (Answer)
					</Label>
					<textarea
						value={localBackText}
						oninput={handleBackTextInput}
						placeholder="Enter the answer..."
						rows={3}
						class="w-full resize-none rounded-md border bg-background px-3 py-2 text-sm placeholder:text-muted-foreground/50 focus:outline-none focus:ring-1 focus:ring-primary/40"
					></textarea>
				</div>

				<!-- Label -->
				<div class="space-y-1.5">
					<Label class="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">Label</Label>
					<input
						type="text"
						value={localLabel}
						oninput={handleLabelInput}
						placeholder="Optional label..."
						class="w-full rounded-md border bg-background px-3 py-1.5 text-xs placeholder:text-muted-foreground/50 focus:outline-none focus:ring-1 focus:ring-primary/40"
					/>
				</div>

				<!-- Tags -->
				<div class="space-y-1.5">
					<Label class="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">Tags</Label>
					<input
						type="text"
						value={localTags}
						oninput={handleTagsInput}
						placeholder="comma, separated, tags"
						class="w-full rounded-md border bg-background px-3 py-1.5 text-xs placeholder:text-muted-foreground/50 focus:outline-none focus:ring-1 focus:ring-primary/40"
					/>
				</div>

				<!-- Warnings -->
				{#if warnings.length > 0}
					<div class="rounded-md border border-warning/30 bg-warning/5 px-3 py-2">
						{#each warnings as w}
							<p class="text-[11px] text-warning-foreground flex items-start gap-1.5">
								<Sparkles class="size-3 flex-shrink-0 mt-0.5" />
								{w}
							</p>
						{/each}
					</div>
				{/if}
			{:else}
				<!-- Excluded state -->
				<div class="rounded-xl bg-muted/50 p-6 text-center">
					<div class="mx-auto mb-3 flex size-12 items-center justify-center rounded-full bg-destructive/10">
						<X class="size-6 text-destructive" />
					</div>
					<p class="text-sm font-medium">Excluded</p>
					<p class="mt-1 text-xs text-muted-foreground">
						This section won't be included in the deck
					</p>
				</div>
			{/if}
		</div>

		<!-- Action bar (sticky bottom) -->
		<div class="flex-shrink-0 border-t px-4 py-2.5">
			<div class="flex items-center gap-1.5">
				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="ghost" size="sm" class="h-7 px-2" onclick={() => onDuplicateCut?.(cut!)}>
							<Copy class="size-3.5" />
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Duplicate cut (⌘D)</Tooltip.Content>
				</Tooltip.Root>

				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="ghost" size="sm" class="h-7 px-2" onclick={() => onSplitCut?.(cut!)}>
							<Scissors class="size-3.5" />
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Split cut (⌘/)</Tooltip.Content>
				</Tooltip.Root>

				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button variant="ghost" size="sm" class="h-7 px-2" onclick={cleanupWhitespace}>
							<Sparkles class="size-3.5" />
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Clean up whitespace</Tooltip.Content>
				</Tooltip.Root>

				<div class="flex-1"></div>

				<Tooltip.Root>
					<Tooltip.Trigger>
						<Button
							variant="ghost"
							size="sm"
							class="h-7 px-2 text-destructive hover:text-destructive"
							onclick={() => onDeleteCut?.(cut!.id)}
						>
							<Trash2 class="size-3.5" />
						</Button>
					</Tooltip.Trigger>
					<Tooltip.Content>Delete cut (⌫)</Tooltip.Content>
				</Tooltip.Root>
			</div>

			<!-- Metadata -->
			<div class="mt-2 flex items-center gap-2 text-[10px] text-muted-foreground/60">
				<span>p{cut.page_number}</span>
				<span>·</span>
				<span>#{cut.section_order}</span>
				{#if cut.origin_module}
					<span>·</span>
					<span>{cut.origin_module}</span>
				{/if}
				{#if cut.card_type && cut.card_type !== 'basic'}
					<span>·</span>
					<span>{cut.card_type}</span>
				{/if}
			</div>
		</div>
	</div>
{/if}
