<script lang="ts">
	/**
	 * LiveCardPreview — always-visible card preview below CutEditor.
	 *
	 * Shows front+back images for the selected cut, with text overlay.
	 * Renders {{c1::text}} cloze syntax with highlights.
	 * Updates instantly on any change (reactive to cut data).
	 */
	import type { Cut } from '$lib/api/types';
	import { apiClient } from '$lib/api/client';

	interface Props {
		cut: Cut | null;
		pairedCut?: Cut | null;
		bookId: number;
	}

	let { cut, pairedCut, bookId }: Props = $props();

	// Render cloze markers as highlighted spans
	function renderCloze(text: string): string {
		if (!text) return '';
		return text
			.replace(/\{\{c(\d+)::(.*?)\}\}/g, '<mark class="rounded bg-warning/20 px-0.5">[$1] $2</mark>')
			.replace(/\n/g, '<br/>');
	}

	let frontImageUrl = $derived(
		cut && cut.id > 0 ? apiClient.getCutImageURL(bookId, cut.id) : ''
	);
	let backImageUrl = $derived(
		pairedCut && pairedCut.id > 0 ? apiClient.getCutImageURL(bookId, pairedCut.id) : ''
	);

	let hasFrontText = $derived(!!cut?.front_text?.trim());
	let hasBackText = $derived(!!cut?.back_text?.trim() || !!pairedCut?.back_text?.trim());
</script>

{#if cut}
	<div class="space-y-3">
		<h3 class="text-[10px] font-bold uppercase tracking-wider text-muted-foreground px-4">
			Card Preview
		</h3>

		<div class="mx-3 overflow-hidden rounded-lg border bg-background shadow-sm">
			<!-- Front side -->
			<div class="border-b">
				<div class="flex items-center gap-1.5 bg-primary/5 px-3 py-1">
					<span class="size-1.5 rounded-full bg-primary"></span>
					<span class="text-[10px] font-medium text-primary">Front</span>
				</div>
				{#if hasFrontText}
					<div class="px-3 py-2 text-xs text-foreground leading-relaxed">
						{@html renderCloze(cut.front_text ?? '')}
					</div>
				{/if}
				{#if frontImageUrl}
					<img src={frontImageUrl} alt="Front" class="w-full block" loading="lazy" />
				{/if}
			</div>

			<!-- Back side -->
			<div>
				<div class="flex items-center gap-1.5 bg-success/5 px-3 py-1">
					<span class="size-1.5 rounded-full bg-success"></span>
					<span class="text-[10px] font-medium text-success">Back</span>
				</div>
				{#if hasBackText}
					<div class="px-3 py-2 text-xs text-foreground leading-relaxed">
						{@html renderCloze(cut.back_text ?? pairedCut?.back_text ?? '')}
					</div>
				{/if}
				{#if backImageUrl}
					<img src={backImageUrl} alt="Back" class="w-full block" loading="lazy" />
				{:else if !hasBackText}
					<div class="px-3 py-3 text-center text-[10px] text-muted-foreground">
						No back content
					</div>
				{/if}
			</div>
		</div>
	</div>
{/if}
