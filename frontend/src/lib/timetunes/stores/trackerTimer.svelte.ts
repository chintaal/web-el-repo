import { activeTimer } from './activeTimer.svelte.js';

function formatElapsed(ms: number): string {
	const totalSeconds = Math.floor(ms / 1000);
	const h = Math.floor(totalSeconds / 3600);
	const m = Math.floor((totalSeconds % 3600) / 60);
	const s = totalSeconds % 60;
	return [h, m, s].map((v) => v.toString().padStart(2, '0')).join(':');
}

export class TrackerTimer {
	running = $state(false);
	startTime = $state<Date | null>(null);
	elapsedMs = $state(0);
	description = $state('');
	selectedProjectId = $state<string | null>(null);
	selectedTagIds = $state<string[]>([]);

	#interval: ReturnType<typeof setInterval> | null = null;

	syncMiniTimer() {
		activeTimer.update({
			mode: 'tracker',
			label: 'Tracking',
			timeDisplay: formatElapsed(this.elapsedMs),
			running: this.running,
			accentColor: '#d97706',
			description: this.description
		});
	}

	start() {
		if (this.running) return;
		this.startTime = new Date();
		this.running = true;
		this.#interval = setInterval(() => {
			this.elapsedMs = this.startTime ? Date.now() - this.startTime.getTime() : 0;
			this.syncMiniTimer();
		}, 1000);
		this.syncMiniTimer();
	}

	stop() {
		this.running = false;
		if (this.#interval) clearInterval(this.#interval);
		this.#interval = null;
		this.syncMiniTimer();
		return {
			startTime: this.startTime,
			elapsedMs: this.elapsedMs
		};
	}

	reset() {
		if (this.#interval) clearInterval(this.#interval);
		this.#interval = null;
		this.startTime = null;
		this.elapsedMs = 0;
		this.description = '';
		this.selectedProjectId = null;
		this.selectedTagIds = [];
		this.running = false;
		activeTimer.clear();
	}

	destroy() {
		if (this.#interval) clearInterval(this.#interval);
	}
}

export const trackerTimer = new TrackerTimer();
