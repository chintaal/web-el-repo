<script lang="ts">
	import type { ManualCutterQaRegions, RegionAnnotation, RegionRole, RegionShape } from '$lib/tb/types/manual-cutter';
	import { normalizePoint, regionToSvgPoints } from '$lib/tb/utils/manual-cutter-helpers';
	import ShapeToolbar from './ShapeToolbar.svelte';

	interface Props {
		imageUrl: string;
		regions: ManualCutterQaRegions;
		onRegionsChange: (regions: ManualCutterQaRegions) => void;
	}

	let { imageUrl, regions, onRegionsChange }: Props = $props();

	let activeShape = $state<RegionShape>('rectangle');
	let activeRole = $state<RegionRole>('question');
	let containerEl = $state<HTMLDivElement | null>(null);
	let displayW = $state(0);
	let displayH = $state(0);

	// In-progress drawing
	let drawing = $state(false);
	let draftPoints = $state<{ x: number; y: number }[]>([]);
	let dragStart = $state<{ x: number; y: number } | null>(null);
	let dragCurrent = $state<{ x: number; y: number } | null>(null);

	function updateDisplaySize(img: HTMLImageElement) {
		displayW = img.clientWidth;
		displayH = img.clientHeight;
	}

	function getRectFromEvent(event: MouseEvent): DOMRect | null {
		if (!containerEl) return null;
		return containerEl.getBoundingClientRect();
	}

	function commitRegion(annotation: RegionAnnotation) {
		const next = { ...regions, [activeRole === 'question' ? 'question' : 'answer']: annotation };
		onRegionsChange(next);
		resetDraft();
	}

	function resetDraft() {
		drawing = false;
		draftPoints = [];
		dragStart = null;
		dragCurrent = null;
	}

	function handleMouseDown(event: MouseEvent) {
		const rect = getRectFromEvent(event);
		if (!rect) return;
		const pt = normalizePoint(event.clientX - rect.left, event.clientY - rect.top, rect);

		if (activeShape === 'rectangle') {
			drawing = true;
			dragStart = pt;
			dragCurrent = pt;
		} else if (activeShape === 'triangle') {
			draftPoints = [...draftPoints, pt];
			if (draftPoints.length === 3) {
				commitRegion({ shape: 'triangle', points: draftPoints });
			}
		} else {
			// polygon: click to add vertices; double-click finishes
			draftPoints = [...draftPoints, pt];
			drawing = true;
		}
	}

	function handleMouseMove(event: MouseEvent) {
		if (activeShape !== 'rectangle' || !dragStart) return;
		const rect = getRectFromEvent(event);
		if (!rect) return;
		dragCurrent = normalizePoint(event.clientX - rect.left, event.clientY - rect.top, rect);
	}

	function handleMouseUp() {
		if (activeShape !== 'rectangle' || !dragStart || !dragCurrent) return;
		const x1 = Math.min(dragStart.x, dragCurrent.x);
		const y1 = Math.min(dragStart.y, dragCurrent.y);
		const x2 = Math.max(dragStart.x, dragCurrent.x);
		const y2 = Math.max(dragStart.y, dragCurrent.y);
		if (x2 - x1 > 0.01 && y2 - y1 > 0.01) {
			commitRegion({
				shape: 'rectangle',
				points: [
					{ x: x1, y: y1 },
					{ x: x2, y: y2 }
				]
			});
		} else {
			resetDraft();
		}
	}

	function handleDblClick(event: MouseEvent) {
		if (activeShape !== 'polygon') return;
		event.preventDefault();
		if (draftPoints.length >= 3) {
			commitRegion({ shape: 'polygon', points: draftPoints });
		}
	}

	function clearActiveRole() {
		const next = { ...regions };
		if (activeRole === 'question') delete next.question;
		else delete next.answer;
		onRegionsChange(next);
		resetDraft();
	}

	function roleColor(role: RegionRole): string {
		return role === 'question' ? 'rgba(59,130,246,0.35)' : 'rgba(34,197,94,0.35)';
	}

	function roleStroke(role: RegionRole): string {
		return role === 'question' ? '#3b82f6' : '#22c55e';
	}

	let draftRect = $derived.by(() => {
		if (!dragStart || !dragCurrent) return null;
		const x = Math.min(dragStart.x, dragCurrent.x) * displayW;
		const y = Math.min(dragStart.y, dragCurrent.y) * displayH;
		const w = Math.abs(dragCurrent.x - dragStart.x) * displayW;
		const h = Math.abs(dragCurrent.y - dragStart.y) * displayH;
		return { x, y, w, h };
	});
</script>

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div class="space-y-3">
	<ShapeToolbar
		{activeShape}
		{activeRole}
		onShapeChange={(s) => {
			activeShape = s;
			resetDraft();
		}}
		onRoleChange={(r) => {
			activeRole = r;
			resetDraft();
		}}
		onClearRole={clearActiveRole}
	/>

	<p class="text-xs text-muted-foreground">
		{#if activeShape === 'rectangle'}
			Drag to draw a {activeRole} region.
		{:else if activeShape === 'triangle'}
			Click three corners for the {activeRole} triangle ({draftPoints.length}/3).
		{:else}
			Click to add polygon points, double-click to finish ({draftPoints.length} points).
		{/if}
	</p>

	<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
	<div
		bind:this={containerEl}
		class="relative inline-block max-w-full cursor-crosshair select-none overflow-hidden rounded-lg border bg-white shadow-sm"
		onmousedown={handleMouseDown}
		onmousemove={handleMouseMove}
		onmouseup={handleMouseUp}
		onmouseleave={handleMouseUp}
		ondblclick={handleDblClick}
		role="application"
		aria-label="Region annotation canvas"
	>
		<img
			src={imageUrl}
			alt="Cut preview"
			class="block max-h-[60vh] w-full object-contain"
			draggable="false"
			onload={(e) => updateDisplaySize(e.currentTarget as HTMLImageElement)}
		/>

		{#if displayW > 0 && displayH > 0}
			<svg
				class="pointer-events-none absolute inset-0"
				width={displayW}
				height={displayH}
				viewBox="0 0 {displayW} {displayH}"
			>
				{#each [
					{ role: 'question' as const, region: regions.question },
					{ role: 'answer' as const, region: regions.answer }
				] as item (item.role)}
					{#if item.region}
						<polygon
							points={regionToSvgPoints(item.region, displayW, displayH)}
							fill={roleColor(item.role)}
							stroke={roleStroke(item.role)}
							stroke-width="2"
						/>
					{/if}
				{/each}

				{#if draftRect}
					<rect
						x={draftRect.x}
						y={draftRect.y}
						width={draftRect.w}
						height={draftRect.h}
						fill={roleColor(activeRole)}
						stroke={roleStroke(activeRole)}
						stroke-width="2"
						stroke-dasharray="4 2"
					/>
				{/if}

				{#if draftPoints.length > 0}
					<polyline
						points={draftPoints.map((p) => `${p.x * displayW},${p.y * displayH}`).join(' ')}
						fill="none"
						stroke={roleStroke(activeRole)}
						stroke-width="2"
						stroke-dasharray="4 2"
					/>
					{#each draftPoints as pt, i (i)}
						<circle cx={pt.x * displayW} cy={pt.y * displayH} r="4" fill={roleStroke(activeRole)} />
					{/each}
				{/if}
			</svg>
		{/if}
	</div>
</div>
