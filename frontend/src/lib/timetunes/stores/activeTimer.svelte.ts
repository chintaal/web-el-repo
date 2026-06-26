export type TimerMode = 'tracker' | 'pomodoro';

export class ActiveTimerState {
	mode = $state<TimerMode | null>(null);
	label = $state('');
	timeDisplay = $state('00:00:00');
	running = $state(false);
	accentColor = $state('#d97706');
	description = $state('');

	update(payload: {
		mode: TimerMode;
		label: string;
		timeDisplay: string;
		running: boolean;
		accentColor?: string;
		description?: string;
	}) {
		this.mode = payload.mode;
		this.label = payload.label;
		this.timeDisplay = payload.timeDisplay;
		this.running = payload.running;
		if (payload.accentColor) this.accentColor = payload.accentColor;
		if (payload.description !== undefined) this.description = payload.description;
	}

	clear() {
		this.mode = null;
		this.label = '';
		this.timeDisplay = '00:00:00';
		this.running = false;
		this.description = '';
	}
}

export const activeTimer = new ActiveTimerState();
