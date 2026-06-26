import { features } from './registry.generated';
import { commands } from '$lib/command/command.svelte';
import { registerEntityType } from '$lib/entities/registry';
import type { FeatureNavItem, SurfaceId } from './types';

let initialized = false;

export function initFeatures() {
	if (initialized) return;
	initialized = true;
	for (const f of features) {
		if (f.commands?.length) commands.register(f.commands);
		if (f.entities?.length) for (const e of f.entities) registerEntityType(e);
	}
}

export { features };

export type ComposedNavItem = FeatureNavItem & { featureId: string };

export const featureNav: ComposedNavItem[] = features.flatMap((f) =>
	(f.nav ?? []).map((n) => ({ ...n, featureId: f.id }))
);

export function navForSurface(surface: SurfaceId): ComposedNavItem[] {
	return featureNav.filter((n) => n.surface === surface);
}

export const homeWidgets = features.flatMap((f) =>
	(f.homeWidgets ?? []).map((id) => ({ id, featureId: f.id }))
);

export const aiTools = features.flatMap((f) => (f.aiTools ?? []).map((id) => ({ id, featureId: f.id })));
