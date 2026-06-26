<script lang="ts">
	/**
	 * FloatingToolbar — appears above text selections in textareas.
	 * Provides quick formatting: Bold, Italic, Highlight, Cloze wrapping.
	 */
	import { Bold, Italic, Highlighter, BracketsIcon, Scissors } from '@lucide/svelte';

	interface Props {
		/** Bind to a textarea element to track selections. */
		target?: HTMLTextAreaElement | null;
		onInsert?: (newValue: string) => void;
	}

	let { target = null, onInsert }: Props = $props();

	let visible = $state(false);
	let x = $state(0);
	let y = $state(0);
	let selStart = $state(0);
	let selEnd = $state(0);

	function checkSelection() {
		if (!target) { visible = false; return; }
		const start = target.selectionStart;
		const end = target.selectionEnd;
		if (start === end) { visible = false; return; }

		selStart = start;
		selEnd = end;

		// Position toolbar above the textarea, offset roughly by selection
		const rect = target.getBoundingClientRect();
		x = rect.left + rect.width / 2;
		y = rect.top - 8;
		visible = true;
	}

	function wrap(prefix: string, suffix: string) {
		if (!target) return;
		const val = target.value;
		const selected = val.slice(selStart, selEnd);
		const newVal = val.slice(0, selStart) + prefix + selected + suffix + val.slice(selEnd);
		onInsert?.(newVal);
		visible = false;
	}

	function wrapCloze() {
		wrap('{{c1::', '}}');
	}

	function handleMouseUp() {
		// Delay slightly so selection is finalized
		requestAnimationFrame(checkSelection);
	}

	$effect(() => {
		if (!target) return;
		target.addEventListener('mouseup', handleMouseUp);
		target.addEventListener('keyup', checkSelection);
		return () => {
			target!.removeEventListener('mouseup', handleMouseUp);
			target!.removeEventListener('keyup', checkSelection);
		};
	});

	const buttons = [
		{ icon: Bold, label: 'Bold', action: () => wrap('**', '**') },
		{ icon: Italic, label: 'Italic', action: () => wrap('*', '*') },
		{ icon: Highlighter, label: 'Highlight', action: () => wrap('==', '==') },
		{ icon: BracketsIcon, label: 'Cloze', action: wrapCloze },
		{ icon: Scissors, label: 'Split', action: () => wrap('', '\n---\n') }
	];
</script>

{#if visible}
	<div
		class="fixed z-[9999] flex items-center gap-0.5 rounded-lg border bg-popover p-1 shadow-xl animate-in fade-in-0 zoom-in-95"
		style="left: {x}px; top: {y}px; transform: translate(-50%, -100%);"
	>
		{#each buttons as btn}
			<button
				type="button"
				class="rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
				title={btn.label}
				onmousedown={(e) => { e.preventDefault(); btn.action(); }}
			>
				<btn.icon class="size-3.5" />
			</button>
		{/each}
	</div>
{/if}
