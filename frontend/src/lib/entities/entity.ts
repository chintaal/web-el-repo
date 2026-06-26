// Uniform entity base — textbook-tools fork (book/chapter only).

export type EntityType = 'book' | 'chapter' | (string & {});

export interface MasteryState {
	retention: number;
	lastReviewed?: string;
	due?: string;
	reps?: number;
}

export interface Provenance {
	sourceType?: string;
	sourceId?: string;
	page?: number;
}

export interface Relation {
	type: string;
	targetId: string;
	targetType: EntityType;
}

export interface Entity {
	id: string;
	type: EntityType;
	title: string;
	workspaceId?: string;
	relations?: Relation[];
	provenance?: Provenance;
	mastery?: MasteryState | null;
	meta?: Record<string, unknown>;
	version?: number;
	createdAt?: string;
	updatedAt?: string;
}
