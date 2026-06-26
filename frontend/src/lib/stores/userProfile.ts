/**
 * User Profile Store
 * ==================
 * Derived store exposing a minimal, typed user profile from the current
 * Supabase session. No extra backend call is needed — the JWT already
 * contains email and sub.
 *
 * Shape:
 *   - id:          Supabase `sub` (UUID string) — the cross-service identity
 *   - email:       user's email address
 *   - displayName: best-effort display name (full_name from user_metadata → email prefix)
 *   - avatarUrl:   optional avatar URL from user_metadata
 *
 * If the backend later exposes a GET /core/me endpoint returning richer profile
 * data (e.g. stored display_name), this store can be extended to merge that in.
 * TODO: merge backend learner profile once GET /core/me is stable.
 */

import { derived } from 'svelte/store';
import { authStore } from './auth';

export interface UserProfile {
	id: string;
	email: string;
	displayName: string;
	avatarUrl: string | null;
}

/**
 * Readable store that resolves to the current user's profile, or null when
 * not signed in. Derives directly from the auth session — no extra fetch.
 */
export const userProfile = derived(authStore, ($auth): UserProfile | null => {
	const user = $auth.user;
	if (!user) return null;

	const meta = (user.user_metadata ?? {}) as Record<string, unknown>;
	const fullName = typeof meta.full_name === 'string' ? meta.full_name : null;
	const name = typeof meta.name === 'string' ? meta.name : null;
	const avatarUrl = typeof meta.avatar_url === 'string' ? meta.avatar_url : null;

	// Derive a display name: full_name > name > email prefix
	const displayName = fullName ?? name ?? (user.email?.split('@')[0] ?? 'User');

	return {
		id: user.id,
		email: user.email ?? '',
		displayName,
		avatarUrl,
	};
});
