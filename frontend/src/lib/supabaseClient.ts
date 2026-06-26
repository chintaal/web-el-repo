/**
 * Supabase Auth Client
 * ====================
 * Initializes the Supabase client for authentication only.
 *
 * This module is the single point of entry for Supabase in the frontend.
 * It does NOT handle any database queries — the backend is the only service
 * that touches the database.
 *
 * Environment variables (set in frontend/.env or root .env):
 *   VITE_SUPABASE_URL        — your project URL (https://<ref>.supabase.co)
 *   VITE_SUPABASE_ANON_KEY   — public anon key (safe to expose to the browser)
 *
 * Usage:
 *   import { supabase } from '$lib/supabaseClient';
 *   const { data: { session } } = await supabase.auth.getSession();
 */
import { createClient } from '@supabase/supabase-js';
import type { Session, SupabaseClient } from '@supabase/supabase-js';

type AuthListener = (_event: string, _session: Session | null) => void;

// Keep the app bootable when Supabase env vars are not set (e.g. local Docker
// builds before auth env wiring is finished). API calls will still 401 until
// real Supabase config is provided.
const _authUnavailableError = { message: 'Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.' };
const disabledSupabase = {
	auth: {
		async getSession() {
			return { data: { session: null }, error: null };
		},
		async getUser() {
			return { data: { user: null }, error: null };
		},
		onAuthStateChange(_callback: AuthListener) {
			return { data: { subscription: { unsubscribe: () => {} } } };
		},
		async signOut() {
			return { error: null };
		},
		async signInWithPassword(_credentials: { email: string; password: string }) {
			return { data: null, error: _authUnavailableError };
		},
		async signUp(_credentials: { email: string; password: string }) {
			return { data: null, error: _authUnavailableError };
		},
		async resetPasswordForEmail(_email: string, _opts?: object) {
			return { data: null, error: _authUnavailableError };
		},
		async updateUser(_attrs: { password?: string; email?: string; data?: object }) {
			return { data: null, error: _authUnavailableError };
		},
	}
};

let _supabase: SupabaseClient | null = null;

export const supabase: SupabaseClient = new Proxy({} as SupabaseClient, {
	get(_target, prop: keyof SupabaseClient) {
		if (!_supabase) {
			const url = import.meta.env.VITE_SUPABASE_URL;
			const key = import.meta.env.VITE_SUPABASE_ANON_KEY;

			if (url && key) {
				_supabase = createClient(url, key, {
					auth: {
						persistSession: true,
						autoRefreshToken: true,
						detectSessionInUrl: true
					}
				});
			} else {
				if (typeof window !== 'undefined') {
					console.warn(
						'[textbook-tools] VITE_SUPABASE_URL and/or VITE_SUPABASE_ANON_KEY are not set. Auth disabled.'
					);
				}
				_supabase = disabledSupabase as unknown as SupabaseClient;
			}
		}
		return _supabase[prop];
	}
});

// ---------------------------------------------------------------------------
// Explicit auth helper functions
// ---------------------------------------------------------------------------
// These are thin wrappers over supabase.auth that provide stable, explicit
// return types, insulating callers from the disabled-stub union type issue
// that can confuse the Svelte language server.

export async function authSignIn(email: string, password: string) {
	return supabase.auth.signInWithPassword({ email, password });
}

export async function authSignUp(email: string, password: string) {
	return supabase.auth.signUp({ email, password });
}

export async function authResetPassword(email: string, redirectTo?: string) {
	return supabase.auth.resetPasswordForEmail(email, redirectTo ? { redirectTo } : undefined);
}

export async function authUpdateUser(attrs: { password?: string; email?: string }) {
	return supabase.auth.updateUser(attrs);
}
