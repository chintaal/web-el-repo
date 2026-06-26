/**
 * Auth Store
 * ==========
 * Reactive Svelte store for the current Supabase session and user.
 * When Supabase is not configured, the store resolves immediately with no session;
 * the backend runs in auth-disabled mode and accepts unauthenticated API calls.
 */

import { writable, derived, get } from 'svelte/store';
import { browser } from '$app/environment';
import type { Session, User } from '@supabase/supabase-js';
import { supabase } from '$lib/supabaseClient';

interface AuthState {
	session: Session | null;
	user: User | null;
	loading: boolean;
}

// When Supabase is not configured, treat auth as immediately ready (no session).
const _authDisabled =
	!import.meta.env.VITE_SUPABASE_URL || !import.meta.env.VITE_SUPABASE_ANON_KEY;

const _auth = writable<AuthState>({
	session: null,
	user: null,
	loading: !_authDisabled
});

let _resolveAuthInit!: (session: Session | null) => void;
export const authInitialized: Promise<Session | null> = new Promise<Session | null>((resolve) => {
	_resolveAuthInit = resolve;
});

if (_authDisabled) {
	_auth.set({ session: null, user: null, loading: false });
	_resolveAuthInit(null);
} else {
	supabase.auth.getSession().then(({ data: { session } }) => {
		_auth.set({
			session,
			user: session?.user ?? null,
			loading: false
		});
		_resolveAuthInit(session);
	});

	supabase.auth.onAuthStateChange((_event, session) => {
		_auth.update((s) => ({
			...s,
			session,
			user: session?.user ?? null,
			loading: false
		}));
	});
}

let _refreshInFlight: Promise<string | null> | null = null;

async function pullFreshAccessToken(): Promise<string | null> {
	if (!browser) {
		return get(_auth).session?.access_token ?? null;
	}

	const { data: { user }, error: userErr } = await supabase.auth.getUser();
	if (userErr || !user) {
		_auth.set({ session: null, user: null, loading: false });
		return null;
	}

	const { data: { session } } = await supabase.auth.getSession();
	if (session) {
		_auth.set({ session, user: session.user, loading: false });
	}
	return session?.access_token ?? null;
}

export async function getAccessTokenForBackend(): Promise<string | null> {
	if (!browser) {
		return get(_auth).session?.access_token ?? null;
	}

	await authInitialized;
	const session = get(_auth).session;
	if (!session) {
		return null;
	}

	const expMs = session.expires_at ? session.expires_at * 1000 : 0;
	const now = Date.now();
	if (expMs > now + 90_000 && session.access_token) {
		return session.access_token;
	}

	if (_refreshInFlight) {
		return _refreshInFlight;
	}

	_refreshInFlight = (async () => {
		try {
			return await pullFreshAccessToken();
		} finally {
			_refreshInFlight = null;
		}
	})();

	return _refreshInFlight;
}

export const authStore = derived(_auth, ($a) => $a);

export function getAuthToken(): string | null {
	return get(_auth).session?.access_token ?? null;
}

export async function syncSessionForApi(): Promise<Session | null> {
	const token = await getAccessTokenForBackend();
	if (!token) return null;
	return get(_auth).session;
}

export async function signOut(): Promise<void> {
	await supabase.auth.signOut();
}
