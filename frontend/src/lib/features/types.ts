// Feature contract for the textbook-tools fork (tb manifest only).
import type { Component } from 'svelte';
import type { Command } from '$lib/command/command.svelte';
import type { EntityTypeConfig } from '$lib/entities/registry';

export type SurfaceId = 'home' | 'library';

export interface FeatureNavItem {
	surface: SurfaceId;
	label: string;
	to: string;
	icon?: Component;
}

export interface FeatureManifest {
	id: string;
	title: string;
	nav?: FeatureNavItem[];
	commands?: Command[];
	entities?: EntityTypeConfig[];
	homeWidgets?: string[];
	aiTools?: string[];
}

export function defineFeature(manifest: FeatureManifest): FeatureManifest {
	return manifest;
}
