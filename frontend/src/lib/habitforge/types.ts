export type Habit = {
	id: number;
	name: string;
	description: string;
	cue: string;
	action: string;
	reward: string;
	streakCount: number;
	completedDates: Date[];
	targetDays: number[];
	reflections: { date: Date; text: string }[];
};

export function isCompletedOnDate(habit: Habit, date: Date): boolean {
	return habit.completedDates.some((d) => d.toDateString() === date.toDateString());
}

export function isCompletedToday(habit: Habit): boolean {
	return isCompletedOnDate(habit, new Date());
}

export function calculateMomentumScore(habit: Habit): number {
	const streakMultiplier = habit.streakCount * 2;
	const reflectionBonus = habit.reflections.length * 5;
	const completionRate = habit.completedDates.length > 0 ? 50 : 0;
	return Math.min(100, streakMultiplier + reflectionBonus + completionRate);
}

export function weeklyCompletionRate(habit: Habit): number {
	const sevenDaysAgo = new Date();
	sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);
	const recent = habit.completedDates.filter((d) => d > sevenDaysAgo).length;
	return Math.round((recent / 7) * 100);
}

export function getStreakMilestone(streak: number): { label: string; variant: 'default' | 'secondary' | 'outline' } | null {
	if (streak >= 60) return { label: '60 Days', variant: 'default' };
	if (streak >= 21) return { label: '21 Days', variant: 'secondary' };
	if (streak >= 7) return { label: 'Week 1', variant: 'outline' };
	return null;
}
