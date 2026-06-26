<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { authUpdateUser } from '$lib/supabaseClient';
	import { authStore, signOut } from '$lib/stores/auth';
	import { userProfile } from '$lib/stores/userProfile';
	import { plan, isPro } from '$lib/stores/plan';
	import { cn } from '$lib/utils.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import BrandIcon from '$lib/components/BrandIcon.svelte';
	import * as Card from '$lib/components/ui/card/index.js';
	import { toast } from '$lib/stores/toast';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import { Skeleton } from '$lib/components/ui/skeleton/index.js';
	import { Empty, EmptyHeader, EmptyTitle, EmptyDescription } from '$lib/components/ui/empty/index.js';
	import { a11y, handleTabKeydown } from '$lib/design/motion';
	import LogOut from '@lucide/svelte/icons/log-out';
	import User from '@lucide/svelte/icons/user';
	import Lock from '@lucide/svelte/icons/lock';
	import Crown from '@lucide/svelte/icons/crown';

	// Active tab, can also be driven by ?tab= query param for deep-linking from
	// the password-reset email flow.
	type Tab = 'profile' | 'password' | 'plan';
	let activeTab = $state<Tab>(
		($page.url.searchParams.get('tab') as Tab | null) ?? 'profile'
	);

	// Password change form state
	let newPassword = $state('');
	let confirmPassword = $state('');
	let pwLoading = $state(false);
	let pwError = $state<string | null>(null);
	let pwSuccess = $state(false);

	// Sign out
	let signingOut = $state(false);

	const tabs = ['profile', 'password', 'plan'] as const;

	function onTabKeydown(e: KeyboardEvent) {
		handleTabKeydown(e, tabs, activeTab, (t) => {
			activeTab = t as Tab;
		});
	}

	async function handleSignOut() {
		if (signingOut) return;
		signingOut = true;
		try {
			await signOut();
			goto('/login', { replaceState: true });
		} finally {
			signingOut = false;
		}
	}

	async function handlePasswordChange(e: SubmitEvent) {
		e.preventDefault();
		if (pwLoading) return;
		pwError = null;
		pwSuccess = false;

		if (newPassword !== confirmPassword) {
			pwError = 'Passwords do not match';
			return;
		}
		if (newPassword.length < 8) {
			pwError = 'Password must be at least 8 characters';
			return;
		}

		pwLoading = true;
		try {
			const { error } = await authUpdateUser({ password: newPassword });
			if (error) throw error;
			pwSuccess = true;
			newPassword = '';
			confirmPassword = '';
			toast.success('Password updated');
		} catch (err: unknown) {
			pwError = err instanceof Error ? err.message : 'Failed to update password';
		} finally {
			pwLoading = false;
		}
	}
</script>

<svelte:head>
	<title>Textbook Tools Account</title>
</svelte:head>

<div class="mx-auto max-w-2xl px-4 py-10">
	<!-- Page header -->
	<div class="mb-8 flex items-center justify-between">
		<div class="flex items-center gap-3">
			<BrandIcon size="sm" source="favicon" interactive={true} href="/" />
			<div>
			<h1 class="text-2xl font-semibold">Account</h1>
			{#if $userProfile}
				<p class="mt-0.5 text-sm text-muted-foreground">{$userProfile.email}</p>
			{/if}
			</div>
		</div>
		<Button variant="ghost" size="sm" onclick={handleSignOut} disabled={signingOut}>
			{#if signingOut}<Spinner class="mr-2 h-4 w-4" />{:else}<LogOut class="mr-2 h-4 w-4" />{/if}
			Sign out
		</Button>
	</div>

	<!-- Tab nav -->
	<div class="mb-6 flex gap-1 border-b" role="tablist" aria-label="Account settings">
		{#each ([['profile', User, 'Profile'], ['password', Lock, 'Password'], ['plan', Crown, 'Plan']] as const) as [tab, Icon, label]}
			<button
				type="button"
				role="tab"
				data-tab={tab}
				id="tab-{tab}"
				aria-selected={activeTab === tab}
				aria-controls="panel-{tab}"
				tabindex={activeTab === tab ? 0 : -1}
				class={cn(
					'flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium transition-colors',
					activeTab === tab
						? 'border-foreground text-foreground'
						: 'border-transparent text-muted-foreground hover:text-foreground',
					a11y.focusRing
				)}
				onclick={() => {
					activeTab = tab;
				}}
				onkeydown={onTabKeydown}
			>
				<Icon class="h-4 w-4" />
				{label}
			</button>
		{/each}
	</div>

	<!-- ── Profile tab ─────────────────────────────────────────────────── -->
	{#if activeTab === 'profile'}
		<div role="tabpanel" id="panel-profile" aria-labelledby="tab-profile">
		<Card.Root>
			<Card.Header>
				<Card.Title>Profile</Card.Title>
				<Card.Description>Your profile identity across Textbook Tools.</Card.Description>
			</Card.Header>
			<Card.Content class="space-y-4">
				{#if $userProfile}
					<div class="space-y-1">
						<Label>Display name</Label>
						<p class="text-sm">{$userProfile.displayName}</p>
					</div>
					<div class="space-y-1">
						<Label>Email</Label>
						<p class="text-sm">{$userProfile.email}</p>
					</div>
					<div class="space-y-1">
						<Label>User ID</Label>
						<p class="font-mono text-xs text-muted-foreground">{$userProfile.id}</p>
					</div>
				{:else if $authStore.loading}
					<div class="space-y-4">
						<Skeleton class="h-4 w-32" />
						<Skeleton class="h-4 w-48" />
						<Skeleton class="h-4 w-64" />
					</div>
				{:else}
					<Empty class="py-6">
						<EmptyHeader>
							<EmptyTitle>Not signed in</EmptyTitle>
							<EmptyDescription>Sign in to view your profile details.</EmptyDescription>
						</EmptyHeader>
					</Empty>
				{/if}
			</Card.Content>
		</Card.Root>
		</div>

	<!-- ── Password tab ────────────────────────────────────────────────── -->
	{:else if activeTab === 'password'}
		<div role="tabpanel" id="panel-password" aria-labelledby="tab-password">
		<Card.Root>
			<Card.Header>
				<Card.Title>Change password</Card.Title>
				<Card.Description>Choose a new password for your account.</Card.Description>
			</Card.Header>
			<Card.Content>
				{#if pwError}
					<p class="mb-4 rounded-lg bg-destructive/10 px-4 py-2 text-sm text-destructive">{pwError}</p>
				{/if}
				{#if pwSuccess}
					<p class="mb-4 rounded-lg bg-success/10 px-4 py-2 text-sm text-success">
						Password updated successfully.
					</p>
				{/if}
				<form onsubmit={handlePasswordChange} class="space-y-4">
					<div class="space-y-1">
						<Label for="new-pw">New password</Label>
						<Input
							id="new-pw"
							type="password"
							autocomplete="new-password"
							placeholder="Min. 8 characters"
							minlength={8}
							bind:value={newPassword}
							required
						/>
					</div>
					<div class="space-y-1">
						<Label for="confirm-pw">Confirm new password</Label>
						<Input
							id="confirm-pw"
							type="password"
							autocomplete="new-password"
							placeholder="Repeat new password"
							bind:value={confirmPassword}
							required
						/>
					</div>
					<Button type="submit" disabled={pwLoading}>
						{#if pwLoading}<Spinner class="mr-2 h-4 w-4" />{/if}
						Update password
					</Button>
				</form>
			</Card.Content>
		</Card.Root>
		</div>

	<!-- ── Plan tab ────────────────────────────────────────────────────── -->
	{:else}
		<div role="tabpanel" id="panel-plan" aria-labelledby="tab-plan">
		<Card.Root>
			<Card.Header>
				<Card.Title class="flex items-center gap-2">
					Current plan
					{#if $isPro}
						<Badge variant="default" class="bg-primary text-primary-foreground hover:bg-primary">Pro</Badge>
					{:else}
						<Badge variant="secondary">Free</Badge>
					{/if}
				</Card.Title>
				<Card.Description>
					{$isPro ? 'You have full access to all features.' : 'Upgrade to unlock all features.'}
				</Card.Description>
			</Card.Header>
			<Card.Content class="space-y-4">
				<div class="rounded-lg border p-4 space-y-2">
					<div class="flex items-center justify-between text-sm">
						<span>PDF book uploads</span>
						<span class="text-muted-foreground">Unlimited</span>
					</div>
					<div class="flex items-center justify-between text-sm">
						<span>Anki deck export</span>
						<span class="{$isPro ? 'text-muted-foreground' : 'text-muted-foreground/50'}">
							{$isPro ? 'Included' : 'Free tier'}
						</span>
					</div>
					<div class="flex items-center justify-between text-sm">
						<span>AI card generation</span>
						<span class="{$isPro ? 'text-muted-foreground' : 'text-muted-foreground/50 line-through'}">
							{$isPro ? 'Included' : 'Pro only'}
						</span>
					</div>
				</div>

				{#if !$isPro}
					<Button class="w-full" disabled>
						<Crown class="mr-2 h-4 w-4" />
						Upgrade to Pro — coming soon
					</Button>
				{/if}
			</Card.Content>
		</Card.Root>
		</div>
	{/if}
</div>
