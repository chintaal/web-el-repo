import type { Component } from 'svelte';
import type { EntityType } from './entity';
import Book from '@lucide/svelte/icons/book';
import Layers from '@lucide/svelte/icons/layers';
import FileText from '@lucide/svelte/icons/file-text';

export interface EntityTypeConfig {
	type: EntityType;
	label: string;
	icon: Component;
}

const registry = new Map<string, EntityTypeConfig>();

export function registerEntityType(cfg: EntityTypeConfig) {
	registry.set(String(cfg.type), cfg);
}

export function entityConfig(type: EntityType): EntityTypeConfig {
	return registry.get(String(type)) ?? { type, label: String(type), icon: FileText };
}

export function allEntityTypes(): EntityTypeConfig[] {
	return [...registry.values()];
}

registerEntityType({ type: 'book', label: 'Book', icon: Book });
registerEntityType({ type: 'chapter', label: 'Chapter', icon: Layers });
