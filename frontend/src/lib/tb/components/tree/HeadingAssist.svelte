<script lang="ts">
	/**
	 * HeadingAssist — teach-by-example detection (the deterministic fallback for
	 * books where auto-parse misses the structure). Presentational: assist state
	 * lives in the page (it owns the canvas-draw flow); this drawer drives it.
	 */
	import type { HeadingExample } from '$lib/api/types';

	let {
		examples, level, armed, busy,
		onSetLevel, onToggleArm, onRemove, onClear, onDetect, onClose,
	}: {
		examples: HeadingExample[];
		level: number;
		armed: boolean;
		busy: boolean;
		onSetLevel: (lvl: number) => void;
		onToggleArm: () => void;
		onRemove: (i: number) => void;
		onClear: () => void;
		onDetect: () => void;
		onClose: () => void;
	} = $props();

	const LEVELS = [
		{ value: 0, label: 'Chapter' },
		{ value: 1, label: 'Section' },
		{ value: 2, label: 'Subsection' },
		{ value: 3, label: 'Sub-sub' },
	];
	const LVL_LABEL = (l: number) => LEVELS.find((x) => x.value === l)?.label ?? `L${l}`;
</script>

<!-- Right-docked panel (NO backdrop) so the canvas stays drawable while marking. -->
<aside class="absolute right-0 top-0 bottom-0 z-30 flex w-[360px] max-w-[92vw] flex-col border-l bg-card shadow-2xl">
		<header class="flex items-center justify-between border-b px-4 py-3">
			<div>
				<h2 class="text-sm font-semibold">Heading assist</h2>
				<p class="text-xs text-muted-foreground">Teach detection by example · deterministic</p>
			</div>
			<button class="rounded-md border px-2 py-1 text-sm hover:bg-muted" onclick={onClose}>✕</button>
		</header>

		<div class="min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-4 text-xs">
			<p class="text-muted-foreground">
				When auto-detection misses the structure, mark a few headings on <b>one chapter</b>:
				pick a level, hit <b>Mark on canvas</b>, then draw a box over a heading. The parser
				learns their typography and finds matching headings across the whole book.
			</p>

			<section>
				<div class="mb-1.5 font-semibold uppercase tracking-wide text-muted-foreground">Level for next mark</div>
				<div class="grid grid-cols-4 gap-1">
					{#each LEVELS as lvl}
						<button
							type="button"
							class="rounded-md border px-1 py-1.5 text-center transition {level === lvl.value ? 'border-primary bg-primary/10 font-medium text-primary' : 'hover:bg-muted'}"
							onclick={() => onSetLevel(lvl.value)}
						>{lvl.label}</button>
					{/each}
				</div>
			</section>

			<button
				type="button"
				class="w-full rounded-md border px-3 py-2 text-sm font-medium transition {armed ? 'border-success bg-success/10 text-success' : 'hover:bg-muted'}"
				onclick={onToggleArm}
			>{armed ? '● Marking — draw on a heading' : 'Mark on canvas'}</button>
			{#if armed}
				<p class="text-[11px] text-success">Draw a box over a <b>{LVL_LABEL(level)}</b> heading on the canvas. Keep marking; switch level as needed.</p>
			{/if}

			<section>
				<div class="mb-1.5 flex items-center justify-between font-semibold uppercase tracking-wide text-muted-foreground">
					<span>Examples ({examples.length})</span>
					{#if examples.length}<button class="normal-case text-muted-foreground hover:text-foreground" onclick={onClear}>clear</button>{/if}
				</div>
				{#if examples.length}
					<ul class="space-y-1">
						{#each examples as ex, i}
							<li class="flex items-center justify-between rounded border px-2 py-1">
								<span>p{ex.page} · <span class="text-muted-foreground">{LVL_LABEL(ex.level)}</span></span>
								<button class="text-muted-foreground hover:text-destructive" onclick={() => onRemove(i)}>✕</button>
							</li>
						{/each}
					</ul>
				{:else}
					<p class="text-muted-foreground">No examples yet. Mark 3–6 headings across one chapter for best results.</p>
				{/if}
			</section>
		</div>

		<footer class="space-y-2 border-t px-4 py-3">
			<button
				class="w-full rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground transition hover:opacity-90 disabled:opacity-50"
				disabled={examples.length === 0 || busy}
				onclick={onDetect}
			>{busy ? 'Detecting across the book…' : `Detect across the book (${examples.length})`}</button>
			<p class="text-center text-[11px] text-muted-foreground">Replaces the current tree with the guided result.</p>
		</footer>
</aside>
