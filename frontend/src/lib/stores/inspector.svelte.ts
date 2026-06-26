// Inspector — the right-hand contextual panel. A single global rune-store holds
// the focused entity; any surface can open it via `inspector.show(entity)`.
// Online-only, UI-only state (no persistence).
//
// Usage (HabitForge):
//   inspector.show({ id: habit.id, type: 'habit', title: habit.name, subtitle: habit.frequency });
//
// Usage (TimeTunes):
//   inspector.show({ id: entry.id, type: 'time-entry', title: entry.project, subtitle: entry.duration });

/** Known entity types — extend as apps adopt the inspector pattern. */
export type InspectorEntityType =
	| 'generic'
	| 'habit'
	| 'time-entry'
	| 'book-block'
	| (string & {});

export interface InspectorEntity {
	id: string;
	type: InspectorEntityType;
	title: string;
	subtitle?: string;
	/** App-specific payload; keep serializable for future AI context. */
	meta?: Record<string, unknown>;
}

const DEFAULT_WIDTH = 320;
const MIN_WIDTH = 280;
const MAX_WIDTH = 480;

class InspectorState {
	open = $state(false);
	entity = $state<InspectorEntity | null>(null);
	width = $state(DEFAULT_WIDTH);

	show(entity: InspectorEntity) {
		this.entity = entity;
		this.open = true;
	}

	close() {
		this.open = false;
	}

	toggle() {
		this.open = !this.open;
	}

	setWidth(next: number) {
		this.width = Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, next));
	}

	resetWidth() {
		this.width = DEFAULT_WIDTH;
	}
}

export const inspector = new InspectorState();
