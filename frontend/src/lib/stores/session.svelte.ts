// session — a Svelte 5 runes facade over the legacy `authStore` (auth.ts).
// auth.ts stays the source of truth (proven Supabase flow); this mirrors it
// into runes so new surfaces and `.svelte.ts` modules get a clean reactive API
// without `$store` syntax. Additive, non-destructive consolidation.
import { authStore } from './auth';
import type { Session, User } from '@supabase/supabase-js';

class SessionState {
	loading = $state(true);
	session = $state<Session | null>(null);
	user = $state<User | null>(null);

	constructor() {
		// Singleton lives for the app lifetime — no unsubscribe needed.
		authStore.subscribe((s) => {
			this.loading = s.loading;
			this.session = s.session;
			this.user = s.user;
		});
	}

	get isAuthenticated(): boolean {
		return !!this.session;
	}

	get displayName(): string {
		const meta = (this.user?.user_metadata ?? {}) as Record<string, unknown>;
		const full = typeof meta.full_name === 'string' ? meta.full_name : null;
		return full ?? this.user?.email?.split('@')[0] ?? 'You';
	}
}

export const session = new SessionState();
