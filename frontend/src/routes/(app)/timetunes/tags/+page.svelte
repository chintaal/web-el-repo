<script lang="ts">
	import { onMount } from 'svelte';
	import { apiClient } from '$lib/api/client';
	import type { TtTag } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import * as AlertDialog from '$lib/components/ui/alert-dialog/index.js';
	import { cn } from '$lib/utils.js';
	import Plus from '@lucide/svelte/icons/plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Search from '@lucide/svelte/icons/search';
	import TagIcon from '@lucide/svelte/icons/tag';

	const COLOR_OPTIONS = [
		'#FF5733', '#33A8FF', '#A233FF', '#33FF57', '#FFD133',
		'#FF33A8', '#33FFC1', '#9E8866', '#66739E', '#9E6672'
	];

	let loading = $state(true);
	let saving = $state(false);
	let tags = $state<TtTag[]>([]);
	let searchQuery = $state('');

	let showCreate = $state(false);
	let editingTag = $state<TtTag | null>(null);
	let deletingTag = $state<TtTag | null>(null);
	let form = $state({ name: '', color: COLOR_OPTIONS[0] });

	async function loadTags() {
		loading = true;
		try {
			tags = await apiClient.listTtTags();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to load tags');
		} finally {
			loading = false;
		}
	}

	onMount(loadTags);

	let filteredTags = $derived(
		[...tags]
			.sort((a, b) => a.name.localeCompare(b.name))
			.filter((t) => t.name.toLowerCase().includes(searchQuery.toLowerCase()))
	);

	function openCreate() {
		form = { name: '', color: COLOR_OPTIONS[Math.floor(Math.random() * COLOR_OPTIONS.length)] };
		showCreate = true;
	}

	function openEdit(tag: TtTag) {
		editingTag = tag;
		form = { name: tag.name, color: tag.color ?? COLOR_OPTIONS[0] };
	}

	async function createTag() {
		if (!form.name.trim() || saving) return;
		saving = true;
		try {
			const created = await apiClient.createTtTag({ name: form.name.trim(), color: form.color });
			tags = [...tags, created];
			showCreate = false;
			toast.success(`"${created.name}" created`);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to create tag');
		} finally {
			saving = false;
		}
	}

	async function saveEdit() {
		if (!editingTag || saving) return;
		saving = true;
		try {
			const updated = await apiClient.updateTtTag(editingTag.id, { name: form.name.trim(), color: form.color });
			tags = tags.map((t) => (t.id === updated.id ? updated : t));
			editingTag = null;
			toast.success('Tag updated');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to update tag');
		} finally {
			saving = false;
		}
	}

	async function confirmDelete() {
		if (!deletingTag) return;
		try {
			await apiClient.deleteTtTag(deletingTag.id);
			tags = tags.filter((t) => t.id !== deletingTag?.id);
			toast.success('Tag deleted');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to delete tag');
		} finally {
			deletingTag = null;
		}
	}
</script>

<div data-accent="amber" class="mx-auto max-w-4xl px-6 py-10 pb-20">
	<header class="mb-8 flex items-start justify-between gap-4">
		<div>
			<h1 class="font-display text-[1.875rem] font-bold leading-tight tracking-tight text-foreground">Tags</h1>
			<p class="mt-1 text-sm text-muted-foreground">Categorize TimeTunes entries</p>
		</div>
		<Button onclick={openCreate}><Plus class="h-4 w-4" />New tag</Button>
	</header>

	<div class="relative mb-6 max-w-xs">
		<Search class="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground/50" />
		<Input bind:value={searchQuery} placeholder="Search tags…" class="h-9 pl-9" />
	</div>

	{#if loading}
		<div class="flex items-center justify-center py-20 text-muted-foreground"><Spinner class="h-5 w-5" /></div>
	{:else if filteredTags.length === 0}
		<div class="flex flex-col items-center py-16 text-center text-muted-foreground">
			<TagIcon class="mb-3 h-8 w-8 opacity-40" />
			<p class="text-sm">{searchQuery ? 'No tags match your search.' : 'No tags yet. Create one to start categorizing entries.'}</p>
		</div>
	{:else}
		<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
			{#each filteredTags as tag (tag.id)}
				<div class="flex items-center justify-between gap-2 rounded-xl border border-border bg-card p-4 shadow-[var(--shadow-xs)]">
					<div class="flex min-w-0 items-center gap-2.5">
						<span class="h-3 w-3 shrink-0 rounded-full" style="background: {tag.color}"></span>
						<span class="truncate text-sm font-medium text-foreground">{tag.name}</span>
					</div>
					<div class="flex shrink-0 items-center gap-1">
						<button class="flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground" onclick={() => openEdit(tag)} title="Edit">
							<Pencil class="h-3.5 w-3.5" />
						</button>
						<button class="flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive" onclick={() => (deletingTag = tag)} title="Delete">
							<Trash2 class="h-3.5 w-3.5" />
						</button>
					</div>
				</div>
			{/each}
		</div>
	{/if}
</div>

{#snippet tagForm()}
	<div class="space-y-4 py-1">
		<div class="space-y-1.5">
			<Label for="tag-name" class="text-sm font-medium">Name</Label>
			<Input id="tag-name" bind:value={form.name} placeholder="e.g. Research" class="h-9" />
		</div>
		<div class="space-y-1.5">
			<Label class="text-sm font-medium">Color</Label>
			<div class="flex flex-wrap gap-1.5 pt-0.5">
				{#each COLOR_OPTIONS as color (color)}
					<button
						type="button"
						class={cn('h-6 w-6 rounded-full border-2 transition-all hover:scale-110', form.color === color ? 'border-foreground/50 scale-110' : 'border-transparent hover:border-foreground/20')}
						style="background: {color}"
						onclick={() => (form.color = color)}
						aria-label={`Use color ${color}`}
					></button>
				{/each}
			</div>
		</div>
	</div>
{/snippet}

<Dialog.Root bind:open={showCreate}>
	<Dialog.Content class="sm:max-w-sm">
		<Dialog.Header><Dialog.Title class="font-display text-lg font-semibold">New tag</Dialog.Title></Dialog.Header>
		{@render tagForm()}
		<Dialog.Footer class="gap-2">
			<Button variant="ghost" size="sm" onclick={() => (showCreate = false)}>Cancel</Button>
			<Button size="sm" onclick={createTag} disabled={!form.name.trim() || saving}>
				{#if saving}<Spinner class="h-3.5 w-3.5" />{/if}Create
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>

<Dialog.Root open={!!editingTag} onOpenChange={(open) => { if (!open) editingTag = null; }}>
	<Dialog.Content class="sm:max-w-sm">
		<Dialog.Header><Dialog.Title class="font-display text-lg font-semibold">Edit tag</Dialog.Title></Dialog.Header>
		{@render tagForm()}
		<Dialog.Footer class="gap-2">
			<Button variant="ghost" size="sm" onclick={() => (editingTag = null)}>Cancel</Button>
			<Button size="sm" onclick={saveEdit} disabled={!form.name.trim() || saving}>
				{#if saving}<Spinner class="h-3.5 w-3.5" />{/if}Save
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>

<AlertDialog.Root open={!!deletingTag} onOpenChange={(open) => { if (!open) deletingTag = null; }}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete tag?</AlertDialog.Title>
			<AlertDialog.Description>This removes "{deletingTag?.name}" from any time entries using it.</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action class="bg-destructive text-destructive-foreground hover:bg-destructive/90" onclick={confirmDelete}>
				Delete
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
