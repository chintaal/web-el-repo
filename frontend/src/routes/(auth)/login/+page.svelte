<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { onMount } from 'svelte';
	import { authSignIn, authSignUp, authResetPassword } from '$lib/supabaseClient';
	import { authStore } from '$lib/stores/auth';
	import { Button } from '$lib/components/ui/button/index.js';
	import BrandIcon from '$lib/components/BrandIcon.svelte';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import BookOpen from '@lucide/svelte/icons/book-open';
	import Zap from '@lucide/svelte/icons/zap';
	import Brain from '@lucide/svelte/icons/brain';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Eye from '@lucide/svelte/icons/eye';
	import EyeOff from '@lucide/svelte/icons/eye-off';

	type AuthView = 'signin' | 'signup' | 'reset';
	let view = $state<AuthView>('signin');

	let email = $state('');
	let password = $state('');
	let showPassword = $state(false);
	let loading = $state(false);
	let error = $state<string | null>(null);
	let successMsg = $state<string | null>(null);
	let resetSent = $state(false);
	let mounted = $state(false);

	let returnTo = $derived($page.url.searchParams.get('returnTo') ?? '/');

	onMount(() => {
		mounted = true;
		const unsubscribe = authStore.subscribe(($auth) => {
			if (!$auth.loading && $auth.session) {
				goto(returnTo, { replaceState: true });
			}
		});
		return unsubscribe;
	});

	function switchView(next: AuthView) {
		view = next;
		error = null;
		successMsg = null;
		password = '';
		showPassword = false;
	}

	async function handleSignIn(e: SubmitEvent) {
		e.preventDefault();
		if (loading) return;
		error = null;
		loading = true;
		try {
			const { error: authErr } = await authSignIn(email, password);
			if (authErr) throw authErr;
		} catch (err: unknown) {
			error = err instanceof Error ? err.message : 'Sign in failed. Please check your credentials.';
		} finally {
			loading = false;
		}
	}

	async function handleSignUp(e: SubmitEvent) {
		e.preventDefault();
		if (loading) return;
		error = null;
		loading = true;
		try {
			const { error: authErr } = await authSignUp(email, password);
			if (authErr) throw authErr;
			successMsg = 'Check your inbox — we sent you a confirmation link.';
		} catch (err: unknown) {
			error = err instanceof Error ? err.message : 'Sign up failed. Please try again.';
		} finally {
			loading = false;
		}
	}

	async function handleReset(e: SubmitEvent) {
		e.preventDefault();
		if (loading) return;
		error = null;
		loading = true;
		try {
			const { error: authErr } = await authResetPassword(
				email,
				`${window.location.origin}/account?tab=password`
			);
			if (authErr) throw authErr;
			resetSent = true;
		} catch (err: unknown) {
			error = err instanceof Error ? err.message : 'Password reset failed.';
		} finally {
			loading = false;
		}
	}

	const features = [
		{ icon: BookOpen, text: 'Upload any PDF book or document' },
		{ icon: Zap, text: 'AI-powered chapter extraction' },
		{ icon: Brain, text: 'Generate Anki flashcards instantly' },
	];
</script>

<svelte:head>
	<title>{view === 'signin' ? 'Sign in' : view === 'signup' ? 'Create account' : 'Reset password'} — Textbook Tools</title>
</svelte:head>

<div class="relative flex min-h-screen overflow-hidden bg-background">

	<!-- ── Left panel — brand ─────────────────────────────────────── -->
	<div class="relative hidden lg:flex lg:w-[52%] flex-col justify-between overflow-hidden bg-gradient-to-br from-[oklch(0.18_0.08_265)] via-[oklch(0.14_0.05_275)] to-[oklch(0.10_0.02_265)] p-12 xl:p-16">
		<!-- Mesh gradients -->
		<div class="pointer-events-none absolute inset-0">
			<div class="absolute -top-32 -left-32 h-96 w-96 rounded-full bg-[oklch(0.42_0.195_265)] opacity-20 blur-[80px]"></div>
			<div class="absolute top-1/3 right-0 h-80 w-80 rounded-full bg-[oklch(0.52_0.17_150)] opacity-10 blur-[100px]"></div>
			<div class="absolute bottom-0 left-1/4 h-64 w-64 rounded-full bg-[oklch(0.74_0.15_85)] opacity-10 blur-[80px]"></div>
		</div>
		<!-- Subtle grid -->
		<div class="pointer-events-none absolute inset-0 opacity-[0.04]"
			style="background-image: linear-gradient(oklch(1 0 0) 1px, transparent 1px), linear-gradient(90deg, oklch(1 0 0) 1px, transparent 1px); background-size: 40px 40px;"></div>

		<!-- Brand -->
		<div class="relative z-10">
			<div class="flex items-center gap-3">
				<div class="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10 backdrop-blur-sm border border-white/15">
					<BrandIcon size="sm" source="favicon" interactive={false} href={null} />
				</div>
				<span class="text-lg font-semibold text-white tracking-tight" style="font-family: var(--font-display)">Textbook Tools</span>
			</div>
		</div>

		<!-- Hero content -->
		<div class="relative z-10 space-y-8">
			<div class="space-y-4">
				<h1 class="text-4xl xl:text-5xl font-bold text-white leading-tight tracking-tight" style="font-family: var(--font-display)">
					Books → Anki<br />in minutes.
				</h1>
				<p class="text-lg text-white/60 leading-relaxed max-w-sm">
					Upload any textbook, extract what matters, and build a spaced-repetition deck — automatically.
				</p>
			</div>

			<ul class="space-y-4">
				{#each features as f (f.text)}
					<li class="flex items-center gap-3">
						<div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10 border border-white/10">
							<f.icon class="h-4 w-4 text-white/70" />
						</div>
						<span class="text-sm text-white/70">{f.text}</span>
					</li>
				{/each}
			</ul>
		</div>

		<!-- Footer quote -->
		<div class="relative z-10 border-t border-white/10 pt-8">
			<blockquote class="text-sm text-white/40 italic leading-relaxed max-w-xs">
				"The secret to getting ahead is getting started."
			</blockquote>
			<p class="mt-1.5 text-xs text-white/25">— Mark Twain</p>
		</div>
	</div>

	<!-- ── Right panel — auth form ────────────────────────────────── -->
	<div class="relative flex flex-1 flex-col items-center justify-center px-6 py-12 lg:px-12 xl:px-20">
		<!-- Mobile brand -->
		<div class="absolute top-6 left-6 flex items-center gap-2 lg:hidden">
			<div class="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10 border border-primary/15">
				<BrandIcon size="sm" source="favicon" interactive={false} href={null} />
			</div>
			<span class="text-sm font-semibold tracking-tight" style="font-family: var(--font-display)">Textbook Tools</span>
		</div>

		<div class="w-full max-w-sm" class:animate-in={mounted}>

			<!-- ── Sign In ─────────────────────────────────────────────── -->
			{#if view === 'signin'}
				<div class="space-y-6">
					<div class="space-y-1.5">
						<h2 class="text-2xl font-bold tracking-tight text-foreground" style="font-family: var(--font-display)">Welcome back</h2>
						<p class="text-sm text-muted-foreground">Sign in to your account to continue</p>
					</div>

					{#if error}
						<div class="flex items-start gap-2.5 rounded-lg border border-destructive/20 bg-destructive/8 px-3.5 py-3 text-sm text-destructive">
							<span class="mt-0.5 block h-1.5 w-1.5 shrink-0 rounded-full bg-destructive"></span>
							{error}
						</div>
					{/if}

					<form onsubmit={handleSignIn} class="space-y-4">
						<div class="space-y-1.5">
							<Label for="email" class="text-sm font-medium">Email</Label>
							<Input
								id="email"
								type="email"
								autocomplete="email"
								placeholder="you@example.com"
								bind:value={email}
								required
								class="h-10"
							/>
						</div>

						<div class="space-y-1.5">
							<div class="flex items-center justify-between">
								<Label for="password" class="text-sm font-medium">Password</Label>
								<button
									type="button"
									class="text-xs text-muted-foreground hover:text-foreground transition-colors"
									onclick={() => switchView('reset')}
								>
									Forgot password?
								</button>
							</div>
							<div class="relative">
								<Input
									id="password"
									type={showPassword ? 'text' : 'password'}
									autocomplete="current-password"
									placeholder="••••••••"
									bind:value={password}
									required
									class="h-10 pr-10"
								/>
								<button
									type="button"
									class="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground/60 hover:text-muted-foreground transition-colors"
									onclick={() => (showPassword = !showPassword)}
									tabindex="-1"
								>
									{#if showPassword}
										<EyeOff class="h-4 w-4" />
									{:else}
										<Eye class="h-4 w-4" />
									{/if}
								</button>
							</div>
						</div>

						<Button type="submit" class="h-10 w-full" disabled={loading}>
							{#if loading}
								<Spinner class="h-4 w-4" />
								Signing in…
							{:else}
								Sign in
							{/if}
						</Button>
					</form>

					<p class="text-center text-sm text-muted-foreground">
						No account yet?{' '}
						<button
							class="font-semibold text-foreground hover:text-primary transition-colors"
							onclick={() => switchView('signup')}
						>
							Create one free
						</button>
					</p>
				</div>

			<!-- ── Sign Up ─────────────────────────────────────────────── -->
			{:else if view === 'signup'}
				<div class="space-y-6">
					<div class="space-y-1.5">
						<button
							class="mb-1 flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
							onclick={() => switchView('signin')}
						>
							<ArrowLeft class="h-3.5 w-3.5" />
							Back to sign in
						</button>
						<h2 class="text-2xl font-bold tracking-tight text-foreground" style="font-family: var(--font-display)">Create account</h2>
						<p class="text-sm text-muted-foreground">Get started — it's free</p>
					</div>

					{#if error}
						<div class="flex items-start gap-2.5 rounded-lg border border-destructive/20 bg-destructive/8 px-3.5 py-3 text-sm text-destructive">
							<span class="mt-0.5 block h-1.5 w-1.5 shrink-0 rounded-full bg-destructive"></span>
							{error}
						</div>
					{/if}
					{#if successMsg}
						<div class="flex items-start gap-2.5 rounded-lg border border-success/20 bg-success/8 px-3.5 py-3 text-sm text-success">
							<span class="mt-0.5 block h-1.5 w-1.5 shrink-0 rounded-full bg-success"></span>
							{successMsg}
						</div>
					{/if}

					<form onsubmit={handleSignUp} class="space-y-4">
						<div class="space-y-1.5">
							<Label for="su-email" class="text-sm font-medium">Email</Label>
							<Input
								id="su-email"
								type="email"
								autocomplete="email"
								placeholder="you@example.com"
								bind:value={email}
								required
								class="h-10"
							/>
						</div>

						<div class="space-y-1.5">
							<Label for="su-password" class="text-sm font-medium">Password</Label>
							<div class="relative">
								<Input
									id="su-password"
									type={showPassword ? 'text' : 'password'}
									autocomplete="new-password"
									placeholder="Min. 8 characters"
									minlength={8}
									bind:value={password}
									required
									class="h-10 pr-10"
								/>
								<button
									type="button"
									class="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground/60 hover:text-muted-foreground transition-colors"
									onclick={() => (showPassword = !showPassword)}
									tabindex="-1"
								>
									{#if showPassword}
										<EyeOff class="h-4 w-4" />
									{:else}
										<Eye class="h-4 w-4" />
									{/if}
								</button>
							</div>
						</div>

						<Button type="submit" class="h-10 w-full" disabled={loading || !!successMsg}>
							{#if loading}
								<Spinner class="h-4 w-4" />
								Creating account…
							{:else}
								Create account
							{/if}
						</Button>
					</form>

					<p class="text-center text-xs text-muted-foreground/70">
						By creating an account you agree to our terms of service.
					</p>
				</div>

			<!-- ── Password Reset ──────────────────────────────────────── -->
			{:else}
				<div class="space-y-6">
					<div class="space-y-1.5">
						<button
							class="mb-1 flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
							onclick={() => switchView('signin')}
						>
							<ArrowLeft class="h-3.5 w-3.5" />
							Back to sign in
						</button>
						<h2 class="text-2xl font-bold tracking-tight text-foreground" style="font-family: var(--font-display)">Reset password</h2>
						<p class="text-sm text-muted-foreground">Enter your email and we'll send a reset link</p>
					</div>

					{#if error}
						<div class="flex items-start gap-2.5 rounded-lg border border-destructive/20 bg-destructive/8 px-3.5 py-3 text-sm text-destructive">
							<span class="mt-0.5 block h-1.5 w-1.5 shrink-0 rounded-full bg-destructive"></span>
							{error}
						</div>
					{/if}

					{#if resetSent}
						<div class="space-y-3 rounded-xl border border-success/20 bg-success/8 p-5 text-center">
							<div class="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-success/15">
								<span class="text-lg">✓</span>
							</div>
							<div>
								<p class="font-semibold text-success text-sm">Email sent!</p>
								<p class="mt-0.5 text-xs text-muted-foreground">Check your inbox for the reset link.</p>
							</div>
						</div>
					{:else}
						<form onsubmit={handleReset} class="space-y-4">
							<div class="space-y-1.5">
								<Label for="reset-email" class="text-sm font-medium">Email</Label>
								<Input
									id="reset-email"
									type="email"
									autocomplete="email"
									placeholder="you@example.com"
									bind:value={email}
									required
									class="h-10"
								/>
							</div>

							<Button type="submit" class="h-10 w-full" disabled={loading}>
								{#if loading}
									<Spinner class="h-4 w-4" />
									Sending link…
								{:else}
									Send reset link
								{/if}
							</Button>
						</form>
					{/if}
				</div>
			{/if}
		</div>
	</div>
</div>
