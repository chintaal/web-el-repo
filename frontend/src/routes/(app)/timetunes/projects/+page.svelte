<script lang="ts">
	import { navigating } from '$app/stores';
	import { apiClient } from '$lib/api/client';
	import type { TtProject } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import * as Dialog from '$lib/components/ui/dialog/index.js';
	import * as AlertDialog from '$lib/components/ui/alert-dialog/index.js';
	import { cn } from '$lib/utils.js';
	import Plus from '@lucide/svelte/icons/plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Archive from '@lucide/svelte/icons/archive';
	import ArchiveRestore from '@lucide/svelte/icons/archive-restore';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import FolderKanban from '@lucide/svelte/icons/folder-kanban';

	const COLOR_OPTIONS = [
		'#FF5733', '#33A8FF', '#A233FF', '#33FF57', '#FFD133',
		'#FF33A8', '#33FFC1', '#9E8866', '#66739E', '#9E6672'
	];

	let { data } = $props();

	let pending = $derived(
		$navigating !== null && $navigating.to?.url.pathname === '/timetunes/projects'
	);

	let projects = $state<TtProject[]>([]);
	let saving = $state(false);

	$effect(() => {
		projects = data.projects;
	});

	let showCreate = $state(false);
	let editingProject = $state<TtProject | null>(null);
	let deletingProject = $state<TtProject | null>(null);
	let form = $state({ name: '', description: '', color: COLOR_OPTIONS[0] });

	function openCreate() {
		form = { name: '', description: '', color: COLOR_OPTIONS[Math.floor(Math.random() * COLOR_OPTIONS.length)] };
		showCreate = true;
	}

	function openEdit(project: TtProject) {
		editingProject = project;
		form = { name: project.name, description: project.description ?? '', color: project.color ?? COLOR_OPTIONS[0] };
	}

	async function createProject() {
		if (!form.name.trim() || saving) return;
		saving = true;
		try {
			const created = await apiClient.createTtProject({
				name: form.name.trim(),
				description: form.description || undefined,
				color: form.color
			});
			projects = [...projects, created];
			showCreate = false;
			toast.success(`"${created.name}" created`);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to create project');
		} finally {
			saving = false;
		}
	}

	async function saveEdit() {
		if (!editingProject || saving) return;
		saving = true;
		try {
			const updated = await apiClient.updateTtProject(editingProject.id, {
				name: form.name.trim(),
				description: form.description || undefined,
				color: form.color
			});
			projects = projects.map((p) => (p.id === updated.id ? updated : p));
			editingProject = null;
			toast.success('Project updated');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to update project');
		} finally {
			saving = false;
		}
	}

	async function toggleArchived(project: TtProject) {
		try {
			const updated = await apiClient.updateTtProject(project.id, { is_archived: !project.is_archived });
			projects = projects.map((p) => (p.id === updated.id ? updated : p));
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to update project');
		}
	}

	async function confirmDelete() {
		if (!deletingProject) return;
		try {
			await apiClient.deleteTtProject(deletingProject.id);
			projects = projects.filter((p) => p.id !== deletingProject?.id);
			toast.success('Project deleted');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to delete project');
		} finally {
			deletingProject = null;
		}
	}
</script>

<div class="mx-auto max-w-4xl px-6 py-8 pb-20">
	<div class="mb-8 flex items-start justify-between gap-4">
		<p class="text-sm text-muted-foreground">Group TimeTunes entries by project</p>
		<Button onclick={openCreate}><Plus class="h-4 w-4" />New project</Button>
	</div>

	{#if pending}
		<div class="overflow-hidden rounded-xl border border-border bg-card" aria-busy="true" aria-label="Loading projects">
			{#each [1, 2, 3, 4] as i (i)}
				<div class="flex items-center gap-3 px-4 py-3">
					<Skeleton class="h-3 w-3 rounded-full" />
					<div class="min-w-0 flex-1 space-y-1.5">
						<Skeleton class="h-4 w-40" />
						<Skeleton class="h-3 w-56" />
					</div>
					<Skeleton class="h-5 w-16 rounded-full" />
				</div>
			{/each}
		</div>
	{:else if projects.length === 0}
		<div class="flex flex-col items-center py-16 text-center text-muted-foreground">
			<FolderKanban class="mb-3 h-8 w-8 opacity-40" />
			<p class="text-sm">No projects yet. Create one to start grouping your time entries.</p>
		</div>
	{:else}
		<div class="overflow-hidden rounded-xl border border-border bg-card shadow-[var(--shadow-xs)]">
			{#each projects as project, i (project.id)}
				<div class={cn('flex items-center gap-3 px-4 py-3', i > 0 && 'border-t border-border/60')}>
					<span class="h-3 w-3 shrink-0 rounded-full" style="background: {project.color}"></span>
					<div class="min-w-0 flex-1">
						<p class="truncate text-sm font-medium text-foreground">{project.name}</p>
						{#if project.description}<p class="truncate text-xs text-muted-foreground">{project.description}</p>{/if}
					</div>
					<span class={cn(
						'shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium',
						project.is_archived ? 'bg-muted text-muted-foreground' : 'bg-primary/10 text-primary'
					)}>
						{project.is_archived ? 'Archived' : 'Active'}
					</span>
					<div class="flex shrink-0 items-center gap-1">
						<button class="flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground" onclick={() => openEdit(project)} title="Edit">
							<Pencil class="h-3.5 w-3.5" />
						</button>
						<button class="flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground" onclick={() => toggleArchived(project)} title={project.is_archived ? 'Unarchive' : 'Archive'}>
							{#if project.is_archived}<ArchiveRestore class="h-3.5 w-3.5" />{:else}<Archive class="h-3.5 w-3.5" />{/if}
						</button>
						<button class="flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive" onclick={() => (deletingProject = project)} title="Delete">
							<Trash2 class="h-3.5 w-3.5" />
						</button>
					</div>
				</div>
			{/each}
		</div>
	{/if}
</div>

{#snippet projectForm()}
	<div class="space-y-4 py-1">
		<div class="space-y-1.5">
			<Label for="project-name" class="text-sm font-medium">Name</Label>
			<Input id="project-name" bind:value={form.name} placeholder="e.g. Side Project" class="h-9" />
		</div>
		<div class="space-y-1.5">
			<Label for="project-desc" class="text-sm font-medium">Description</Label>
			<Input id="project-desc" bind:value={form.description} placeholder="Optional" class="h-9" />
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
		<Dialog.Header>
			<Dialog.Title class="font-display text-lg font-semibold">New project</Dialog.Title>
		</Dialog.Header>
		{@render projectForm()}
		<Dialog.Footer class="gap-2">
			<Button variant="ghost" size="sm" onclick={() => (showCreate = false)}>Cancel</Button>
			<Button size="sm" onclick={createProject} disabled={!form.name.trim() || saving}>
				{#if saving}<Spinner class="h-3.5 w-3.5" />{/if}Create
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>

<Dialog.Root open={!!editingProject} onOpenChange={(open) => { if (!open) editingProject = null; }}>
	<Dialog.Content class="sm:max-w-sm">
		<Dialog.Header>
			<Dialog.Title class="font-display text-lg font-semibold">Edit project</Dialog.Title>
		</Dialog.Header>
		{@render projectForm()}
		<Dialog.Footer class="gap-2">
			<Button variant="ghost" size="sm" onclick={() => (editingProject = null)}>Cancel</Button>
			<Button size="sm" onclick={saveEdit} disabled={!form.name.trim() || saving}>
				{#if saving}<Spinner class="h-3.5 w-3.5" />{/if}Save
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>

<AlertDialog.Root open={!!deletingProject} onOpenChange={(open) => { if (!open) deletingProject = null; }}>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete project?</AlertDialog.Title>
			<AlertDialog.Description>
				This deletes "{deletingProject?.name}". Time entries using it become unassigned, not deleted.
			</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action class="bg-destructive text-destructive-foreground hover:bg-destructive/90" onclick={confirmDelete}>
				Delete
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
