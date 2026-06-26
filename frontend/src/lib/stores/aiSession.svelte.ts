// aiSession — ambient AI state shared across surfaces. Any component can call
// `aiSession.ask(text, entity)`; the conversation carries the focused entity as
// context. Replies are stubbed until real streaming is wired up.
import type { InspectorEntity } from './inspector.svelte';

export interface AiMessage {
	role: 'user' | 'assistant';
	content: string;
}

class AiSessionState {
	open = $state(false);
	streaming = $state(false);
	context = $state<InspectorEntity | null>(null);
	messages = $state<AiMessage[]>([]);

	ask(text: string, context?: InspectorEntity | null) {
		if (context !== undefined) this.context = context;
		this.messages.push({ role: 'user', content: text });
		this.open = true;
		this.streaming = true;
		// Stubbed reply until the Ask surface wires real streaming (M6).
		const ctx = this.context ? ` about “${this.context.title}”` : '';
		setTimeout(() => {
			this.messages.push({
				role: 'assistant',
				content: `(stub) I'd answer your question${ctx} here. Streaming AI arrives with the Ask surface.`
			});
			this.streaming = false;
		}, 300);
	}

	clear() {
		this.messages = [];
		this.context = null;
		this.streaming = false;
	}
}

export const aiSession = new AiSessionState();
