<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import type { Area } from '$lib/api/client';
	import {
		areas,
		currentAreaId,
		currentTopicId,
		sidebarExpandedAreas,
		toggleSidebarArea,
		optimisticCreateArea,
		optimisticCreateTopic,
		optimisticRenameArea,
		optimisticRenameTopic,
		optimisticDeleteArea,
		optimisticDeleteTopic,
		optimisticMoveTopic,
		optimisticReorderAreas
	} from '$lib/stores/library';
	import { theme } from '$lib/stores/theme';
	import { toast } from '$lib/stores/toast';
	import { onMount } from 'svelte';
	import * as Sidebar from '$lib/components/ui/sidebar/index.js';
	import * as Collapsible from '$lib/components/ui/collapsible/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import BrandNameLogo from '$lib/components/BrandNameLogo.svelte';
	import TreeSidebarNavItem from '$lib/components/sidebar/TreeSidebarNavItem.svelte';
	import TreeSidebarSection from '$lib/components/sidebar/TreeSidebarSection.svelte';
	import {
		libraryNavItems,
		toolsNavItems,
		appsNavItems,
		accountNavItems
	} from '$lib/components/sidebar/sidebar-nav-config';
	import { cn } from '$lib/utils.js';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Search from '@lucide/svelte/icons/search';
	import Plus from '@lucide/svelte/icons/plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Sun from '@lucide/svelte/icons/sun';
	import Moon from '@lucide/svelte/icons/moon';
	import LogOut from '@lucide/svelte/icons/log-out';
	import { userProfile } from '$lib/stores/userProfile';
	import { signOut } from '$lib/stores/auth';

	let { areas: layoutAreas = [] }: { areas?: Area[] } = $props();

	const navItemClass =
		'rounded-lg h-8 text-[13px] transition-all duration-200 ease-out';
	const areaActiveClass =
		'data-[active=true]:bg-sidebar-accent data-[active=true]:text-sidebar-foreground data-[active=true]:font-semibold data-[active=true]:shadow-[inset_0_1px_0_0_color-mix(in_oklch,var(--sidebar-foreground)_8%,transparent)]';

	let searchQuery = $state('');
	let showNewAreaInput = $state(false);
	let newAreaName = $state('');
	let newTopicFor = $state<number | null>(null);
	let newTopicName = $state('');
	let editingArea = $state<number | null>(null);
	let editingTopic = $state<number | null>(null);
	let editName = $state('');
	let contextMenu = $state<{ x: number; y: number; type: 'area' | 'topic'; id: number; areaId?: number } | null>(null);

	let dragType = $state<'area' | 'topic' | null>(null);
	let dragId = $state<number | null>(null);
	let dragOverId = $state<number | null>(null);
	let dragOverType = $state<'area' | 'topic' | null>(null);

	onMount(() => {
		function closeCtx() { contextMenu = null; }
		document.addEventListener('click', closeCtx);
		return () => document.removeEventListener('click', closeCtx);
	});

	/** Layout snapshot until the shared store is populated; store wins after mutations. */
	let sidebarAreas = $derived(
		$areas.length > 0 || layoutAreas.length === 0 ? $areas : layoutAreas
	);

	let filteredAreas = $derived.by(() => {
		if (!searchQuery.trim()) return sidebarAreas;
		const q = searchQuery.toLowerCase();
		return sidebarAreas
			.map((area) => {
				const areaMatch = area.name.toLowerCase().includes(q);
				const matchedTopics = (area.topics ?? []).filter((t) => t.name.toLowerCase().includes(q));
				if (areaMatch || matchedTopics.length > 0) {
					return { ...area, topics: areaMatch ? area.topics : matchedTopics };
				}
				return null;
			})
			.filter(Boolean) as Area[];
	});

	function createArea() {
		const name = newAreaName.trim();
		if (!name) return;
		newAreaName = '';
		showNewAreaInput = false;
		optimisticCreateArea(name)
			.then(() => toast.success(`Area "${name}" created`))
			.catch((e: unknown) => toast.error(e instanceof Error ? e.message : 'Failed to create area'));
	}

	function createTopic(areaId: number) {
		const name = newTopicName.trim();
		if (!name) return;
		newTopicName = '';
		newTopicFor = null;
		optimisticCreateTopic(areaId, name)
			.then(() => toast.success(`Topic "${name}" created`))
			.catch((e: unknown) => toast.error(e instanceof Error ? e.message : 'Failed to create topic'));
	}

	async function startRename(type: 'area' | 'topic', id: number, currentName: string) {
		contextMenu = null;
		editName = currentName;
		if (type === 'area') { editingArea = id; editingTopic = null; }
		else { editingTopic = id; editingArea = null; }
	}

	function commitRename(type: 'area' | 'topic', id: number) {
		const name = editName.trim();
		if (!name) return;
		editingArea = null;
		editingTopic = null;
		const action = type === 'area' ? optimisticRenameArea(id, name) : optimisticRenameTopic(id, name);
		action.catch((e: unknown) => toast.error(e instanceof Error ? e.message : 'Failed to rename'));
	}

	async function deleteItem(type: 'area' | 'topic', id: number) {
		contextMenu = null;
		const label = type === 'area' ? 'area' : 'topic';
		if (!confirm(`Delete this ${label}? This cannot be undone.`)) return;
		try {
			if (type === 'area') await optimisticDeleteArea(id);
			else await optimisticDeleteTopic(id);
			toast.success(`${label.charAt(0).toUpperCase() + label.slice(1)} deleted`);
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to delete');
		}
	}

	function handleAreaClick(areaId: number) {
		if (isTempId(areaId)) return;
		currentAreaId.set(areaId);
		currentTopicId.set(null);
		toggleSidebarArea(areaId);
		goto(`/library/area/${areaId}`);
	}

	function handleTopicClick(topicId: number, areaId: number) {
		if (isTempId(topicId)) return;
		currentAreaId.set(areaId);
		currentTopicId.set(topicId);
		goto(`/library/topic/${topicId}`);
	}

	function onContextMenu(e: MouseEvent, type: 'area' | 'topic', id: number, areaId?: number) {
		e.preventDefault();
		contextMenu = { x: e.clientX, y: e.clientY, type, id, areaId };
	}

	function onDragStart(e: DragEvent, type: 'area' | 'topic', id: number) {
		dragType = type;
		dragId = id;
		if (e.dataTransfer) {
			e.dataTransfer.effectAllowed = 'move';
			e.dataTransfer.setData('text/plain', `${type}:${id}`);
		}
	}

	function onDragOver(e: DragEvent, type: 'area' | 'topic', id: number) {
		e.preventDefault();
		if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
		dragOverId = id;
		dragOverType = type;
	}

	function onDragLeave() { dragOverId = null; dragOverType = null; }

	async function onDrop(e: DragEvent, targetType: 'area' | 'topic', targetId: number) {
		e.preventDefault();
		dragOverId = null;
		dragOverType = null;
		if (!dragType || !dragId) return;
		try {
			if (dragType === 'topic' && targetType === 'area') {
				await optimisticMoveTopic(dragId, targetId);
				toast.success('Topic moved');
			} else if (dragType === 'area' && targetType === 'area' && dragId !== targetId) {
				const ids = $areas.map((a) => a.id);
				const fromIdx = ids.indexOf(dragId);
				const toIdx = ids.indexOf(targetId);
				if (fromIdx !== -1 && toIdx !== -1) {
					ids.splice(fromIdx, 1);
					ids.splice(toIdx, 0, dragId);
					await optimisticReorderAreas(ids);
				}
			}
		} catch (e: unknown) {
			toast.error(e instanceof Error ? e.message : 'Failed to move');
		}
		dragType = null;
		dragId = null;
	}

	function onDragEnd() {
		dragType = null;
		dragId = null;
		dragOverId = null;
		dragOverType = null;
	}

	let userInitials = $derived.by(() => {
		if (!$userProfile?.displayName) return '?';
		return $userProfile.displayName
			.split(' ')
			.map((w) => w[0])
			.slice(0, 2)
			.join('')
			.toUpperCase();
	});
</script>

<Sidebar.Root collapsible="icon" variant="floating">

	<!-- ── Header ─────────────────────────────────────────────────── -->
	<Sidebar.Header class="border-b border-sidebar-border/40 px-3 py-3.5">
		<Sidebar.MenuButton
			class="flex-1 justify-start rounded-lg px-0 py-0 hover:bg-transparent focus-visible:ring-0"
			tooltipContent="Cogito"
			onclick={() => goto('/')}
		>
			<BrandNameLogo size="lg" interactive={false} href={null} bare={true} />
		</Sidebar.MenuButton>
	</Sidebar.Header>

	<!-- ── Content ────────────────────────────────────────────────── -->
	<Sidebar.Content class="gap-0 overflow-y-auto overflow-x-hidden py-2">

		<!-- Search -->
		<Sidebar.Group class="px-2 pb-2">
			<div class="relative">
				<Search class="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-sidebar-foreground/40 pointer-events-none" />
				<Sidebar.Input
					placeholder="Search areas…"
					bind:value={searchQuery}
					class="h-8 pl-8 rounded-lg border-0 bg-sidebar-accent/50 text-sm text-sidebar-foreground placeholder:text-sidebar-foreground/40 shadow-[inset_0_1px_2px_0_color-mix(in_oklch,var(--sidebar-foreground)_4%,transparent)] focus-visible:ring-1 focus-visible:ring-sidebar-ring/50 focus-visible:bg-sidebar-accent transition-colors duration-200"
				/>
			</div>
		</Sidebar.Group>

		<TreeSidebarSection title="Library">
			<Sidebar.Menu>
				{#each libraryNavItems as nav (nav.id)}
					<TreeSidebarNavItem
						href={nav.href}
						label={nav.label}
						icon={nav.icon}
						isActive={nav.match($page.url.pathname)}
						liveStateKey={nav.liveStateKey}
					/>
				{/each}
			</Sidebar.Menu>
		</TreeSidebarSection>

		<TreeSidebarSection title="Tools">
			<Sidebar.Menu>
				{#each toolsNavItems as nav (nav.id)}
					<TreeSidebarNavItem
						href={nav.href}
						label={nav.label}
						icon={nav.icon}
						isActive={nav.match($page.url.pathname)}
						liveStateKey={nav.liveStateKey}
					/>
				{/each}
			</Sidebar.Menu>
		</TreeSidebarSection>

		<TreeSidebarSection title="Apps">
			<Sidebar.Menu>
				{#each appsNavItems as nav (nav.id)}
					<TreeSidebarNavItem
						href={nav.href}
						label={nav.label}
						icon={nav.icon}
						isActive={nav.match($page.url.pathname)}
						liveStateKey={nav.liveStateKey}
					/>
				{/each}
			</Sidebar.Menu>
		</TreeSidebarSection>

		<Sidebar.Separator class="mx-3 mb-2 bg-sidebar-border/50" />

		<TreeSidebarSection title="Areas">
			{#snippet action()}
				<button
					class="flex h-4 w-4 items-center justify-center rounded text-sidebar-foreground/40 hover:text-sidebar-foreground hover:bg-sidebar-accent transition-colors duration-200"
					title="New area"
					onclick={() => {
						showNewAreaInput = true;
						newAreaName = '';
					}}
				>
					<Plus class="h-3 w-3" />
				</button>
			{/snippet}
			<Sidebar.Menu>
					{#each filteredAreas as area (area.id)}
						{@const expanded = $sidebarExpandedAreas.has(area.id)}
						{@const isAreaActive = $currentAreaId === area.id && $currentTopicId === null}
						{@const isDragOver = dragOverId === area.id && dragOverType === 'area'}
						<Sidebar.MenuItem class="relative">
							{#if isAreaActive}
								<span
									class="pointer-events-none absolute inset-y-1 left-0 z-10 w-0.5 rounded-full bg-sidebar-primary shadow-[0_0_8px_color-mix(in_oklch,var(--sidebar-primary)_60%,transparent)]"
									aria-hidden="true"
								></span>
							{/if}
							<Collapsible.Root open={expanded} onOpenChange={() => toggleSidebarArea(area.id)}>
								<!-- svelte-ignore a11y_no_static_element_interactions -->
								<div
									class={cn(
										'flex w-full items-center gap-0.5 rounded-lg transition-all duration-200 ease-out',
										isDragOver && 'bg-sidebar-accent ring-1 ring-sidebar-ring/30'
									)}
									draggable="true"
									ondragstart={(e) => onDragStart(e, 'area', area.id)}
									ondragover={(e) => onDragOver(e, 'area', area.id)}
									ondragleave={onDragLeave}
									ondrop={(e) => onDrop(e, 'area', area.id)}
									ondragend={onDragEnd}
									oncontextmenu={(e) => onContextMenu(e, 'area', area.id)}
								>
									<Sidebar.MenuButton
										isActive={isAreaActive}
										class={cn(
											'flex-1 justify-start gap-2 px-2 text-sidebar-foreground/75 hover:text-sidebar-foreground hover:bg-sidebar-accent/80 [&>span:last-child]:truncate',
											navItemClass,
											areaActiveClass
										)}
										tooltipContent={area.name}
										onclick={() => {
											toggleSidebarArea(area.id);
											handleAreaClick(area.id);
										}}
									>
										<ChevronRight
											class={cn(
												'h-3.5 w-3.5 shrink-0 text-sidebar-foreground/30 transition-transform duration-200 ease-out',
												expanded && 'rotate-90 text-sidebar-foreground/50'
											)}
										/>
										{#if editingArea === area.id}
											<Input
												class="h-6 flex-1 min-w-0 text-xs border-sidebar-ring/50 bg-sidebar focus-visible:ring-1"
												bind:value={editName}
												onkeydown={(e) => {
													if (e.key === 'Enter') commitRename('area', area.id);
													if (e.key === 'Escape') editingArea = null;
												}}
												onblur={() => commitRename('area', area.id)}
												onclick={(e) => e.stopPropagation()}
											/>
										{:else}
											<span
												class="h-2 w-2 shrink-0 rounded-full ring-1 ring-black/5 dark:ring-white/10"
												style="background: {area.color || 'var(--sidebar-primary)'}"
											></span>
											<span class="truncate flex-1">{area.name}</span>
											<span class="ml-auto tabular-nums text-[11px] text-sidebar-foreground/35 shrink-0">
												{(area.topics ?? []).length}
											</span>
										{/if}
									</Sidebar.MenuButton>
									{#if !editingArea || editingArea !== area.id}
										<Button
											variant="ghost"
											size="icon"
											class="h-6 w-6 shrink-0 opacity-0 group-hover/menu-item:opacity-100 hover:opacity-100 transition-all duration-200 text-sidebar-foreground/40 hover:text-sidebar-foreground hover:bg-sidebar-accent"
											title="Add topic"
											onclick={(e) => {
												e.stopPropagation();
												newTopicFor = newTopicFor === area.id ? null : area.id;
												newTopicName = '';
											}}
										>
											<Plus class="h-3 w-3" />
										</Button>
									{/if}
								</div>

								<Collapsible.Content>
									<Sidebar.MenuSub class="ml-5 border-l border-sidebar-border/50 pl-2">
										{#each (area.topics ?? []) as topic (topic.id)}
											{@const isTopicActive = $currentTopicId === topic.id}
											<Sidebar.MenuSubItem class="relative">
												{#if isTopicActive}
													<span
														class="pointer-events-none absolute inset-y-1 -left-2 z-10 w-0.5 rounded-full bg-sidebar-primary/80"
														aria-hidden="true"
													></span>
												{/if}
												<!-- svelte-ignore a11y_no_static_element_interactions -->
												<div
													class={cn(
														'flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-[12.5px] transition-all duration-200 ease-out cursor-pointer',
														isTopicActive
															? 'bg-sidebar-accent text-sidebar-foreground font-semibold shadow-[inset_0_1px_0_0_color-mix(in_oklch,var(--sidebar-foreground)_6%,transparent)]'
															: 'text-sidebar-foreground/60 hover:text-sidebar-foreground hover:bg-sidebar-accent/60',
														dragOverId === topic.id && dragOverType === 'topic' && 'bg-sidebar-accent ring-1 ring-sidebar-ring/20'
													)}
													draggable="true"
													ondragstart={(e) => onDragStart(e, 'topic', topic.id)}
													ondragover={(e) => onDragOver(e, 'topic', topic.id)}
													ondragleave={onDragLeave}
													ondragend={onDragEnd}
													oncontextmenu={(e) => onContextMenu(e, 'topic', topic.id, area.id)}
												>
													{#if editingTopic === topic.id}
														<Input
															class="h-6 flex-1 min-w-0 text-xs"
															bind:value={editName}
															onkeydown={(e) => {
																if (e.key === 'Enter') commitRename('topic', topic.id);
																if (e.key === 'Escape') editingTopic = null;
															}}
															onblur={() => commitRename('topic', topic.id)}
															onclick={(e) => e.stopPropagation()}
														/>
													{:else}
														<button
															class="flex flex-1 items-center gap-2 truncate text-left min-w-0"
															onclick={() => handleTopicClick(topic.id, area.id)}
														>
															<span class="text-sm leading-none shrink-0">{topic.icon || '📄'}</span>
															<span class="truncate">{topic.name}</span>
															<span class="ml-auto tabular-nums text-[11px] text-sidebar-foreground/35 shrink-0">
																{topic.book_count}
															</span>
														</button>
													{/if}
												</div>
											</Sidebar.MenuSubItem>
										{/each}
										{#if newTopicFor === area.id}
											<Sidebar.MenuSubItem>
												<Input
													class="h-7 text-xs"
													placeholder="Topic name…"
													bind:value={newTopicName}
													onkeydown={(e) => {
														if (e.key === 'Enter') createTopic(area.id);
														if (e.key === 'Escape') newTopicFor = null;
													}}
												/>
											</Sidebar.MenuSubItem>
										{/if}
									</Sidebar.MenuSub>
								</Collapsible.Content>
							</Collapsible.Root>
						</Sidebar.MenuItem>
					{/each}

					{#if filteredAreas.length === 0 && searchQuery.trim()}
						<li class="px-2 py-2 text-[12px] text-sidebar-foreground/40 italic">No matching areas</li>
					{/if}

					{#if showNewAreaInput}
						<Sidebar.MenuItem>
							<Input
								class="h-8 text-sm"
								placeholder="Area name…"
								bind:value={newAreaName}
								onkeydown={(e) => {
									if (e.key === 'Enter') createArea();
									if (e.key === 'Escape') showNewAreaInput = false;
								}}
							/>
						</Sidebar.MenuItem>
					{/if}
				</Sidebar.Menu>
		</TreeSidebarSection>
	</Sidebar.Content>

	<!-- ── Footer / Account ───────────────────────────────────────── -->
	<Sidebar.Footer class="border-t border-sidebar-border/40 px-2 py-2 space-y-1 shadow-[inset_0_1px_0_0_color-mix(in_oklch,var(--sidebar-foreground)_4%,transparent)]">
		<TreeSidebarSection title="Account" class="pb-0" contentClass="space-y-0.5">
			{#if $userProfile}
				<div
					class="flex items-center rounded-lg px-2 py-1.5 hover:bg-sidebar-accent/60 transition-all duration-200 ease-out cursor-default shadow-[inset_0_1px_0_0_color-mix(in_oklch,var(--sidebar-foreground)_4%,transparent)]"
				>
					<div
						class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-primary/15 text-primary ring-1 ring-primary/20 text-xs font-bold shadow-sm"
						style="font-family: var(--font-display)"
					>
						{userInitials}
					</div>
					<div class="min-w-0 flex-1 px-2">
						<p class="truncate text-[12.5px] font-semibold text-sidebar-foreground/90 leading-tight">
							{$userProfile.displayName}
						</p>
						<p class="truncate text-[11px] text-sidebar-foreground/45 leading-tight">
							{$userProfile.email}
						</p>
					</div>
				</div>
			{/if}

			<Sidebar.Menu>
				{#each accountNavItems as nav (nav.id)}
					<TreeSidebarNavItem
						href={nav.href}
						label={nav.label}
						icon={nav.icon}
						isActive={nav.match($page.url.pathname)}
					/>
				{/each}
			</Sidebar.Menu>

			<button
				class="flex w-full items-center rounded-lg px-2.5 py-1.5 text-[12.5px] text-sidebar-foreground/50 hover:text-sidebar-foreground/80 hover:bg-sidebar-accent/60 transition-all duration-200 ease-out"
				onclick={() => theme.toggle()}
				aria-label="Toggle theme"
			>
				<Sun class="h-3.5 w-3.5 shrink-0 opacity-70 dark:hidden" />
				<Moon class="h-3.5 w-3.5 shrink-0 opacity-70 hidden dark:block" />
				<span class="ml-2.5">{$theme === 'dark' ? 'Dark mode' : 'Light mode'}</span>
			</button>

			<button
				class="flex w-full items-center rounded-lg px-2.5 py-1.5 text-[12.5px] text-sidebar-foreground/50 hover:text-destructive hover:bg-destructive/10 transition-all duration-200 ease-out"
				onclick={async () => {
					await signOut();
					goto('/login');
				}}
			>
				<LogOut class="h-3.5 w-3.5 shrink-0 opacity-70" />
				<span class="ml-2.5">Sign out</span>
			</button>
		</TreeSidebarSection>
	</Sidebar.Footer>
	<Sidebar.Rail />
</Sidebar.Root>

<!-- ── Context menu ────────────────────────────────────────────── -->
{#if contextMenu}
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="fixed z-50 min-w-44 overflow-hidden rounded-xl border border-border bg-popover p-1 text-popover-foreground shadow-[var(--shadow-lg)] animate-scale"
		style="left: {contextMenu.x}px; top: {contextMenu.y}px"
		onclick={(e) => e.stopPropagation()}
		onkeydown={(e) => { if (e.key === 'Escape') contextMenu = null; }}
		role="menu"
		tabindex="-1"
	>
		<button
			class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm transition-colors hover:bg-accent outline-none"
			onclick={() => contextMenu && startRename(contextMenu.type, contextMenu.id, '')}
			role="menuitem"
		>
			<Pencil class="h-3.5 w-3.5 text-muted-foreground" />
			Rename
		</button>
		<button
			class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm text-destructive transition-colors hover:bg-destructive/8 outline-none"
			onclick={() => contextMenu && deleteItem(contextMenu.type, contextMenu.id)}
			role="menuitem"
		>
			<Trash2 class="h-3.5 w-3.5" />
			Delete
		</button>
		{#if contextMenu?.type === 'topic' && contextMenu.areaId}
			<div class="mx-1 my-1 h-px bg-border"></div>
			<div class="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground/60">Move to</div>
			{#each $areas.filter((a) => a.id !== contextMenu?.areaId) as area (area.id)}
				<button
					class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm transition-colors hover:bg-accent outline-none"
					onclick={async () => {
						if (!contextMenu) return;
						const topicId = contextMenu.id;
						const targetAreaId = area.id;
						contextMenu = null;
						try {
							await optimisticMoveTopic(topicId, targetAreaId);
							toast.success('Topic moved');
						} catch (e: unknown) {
							toast.error(e instanceof Error ? e.message : 'Failed to move topic');
						}
					}}
					role="menuitem"
				>
					<span
						class="h-2.5 w-2.5 shrink-0 rounded-full ring-1 ring-black/5 dark:ring-white/10"
						style="background: {area.color || 'var(--primary)'}"
					></span>
					<span class="truncate">{area.name}</span>
				</button>
			{/each}
		{/if}
	</div>
{/if}
