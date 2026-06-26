// Inspector — the right-hand contextual panel. A single global rune-store holds
// the focused entity; any surface can open it via `inspector.show(entity)`.
// Online-only, UI-only state (no persistence).

export interface InspectorEntity {
	id: string;
	type: string;
	title: string;
	subtitle?: string;
}

class InspectorState {
	open = $state(false);
	entity = $state<InspectorEntity | null>(null);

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
}

export const inspector = new InspectorState();
