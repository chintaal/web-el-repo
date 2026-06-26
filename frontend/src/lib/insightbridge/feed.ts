export type InsightFeedItem = {
	id: string;
	app: string;
	appColor: string;
	title: string;
	summary: string;
	metric?: string;
	metricLabel?: string;
	trend?: 'up' | 'down' | 'flat';
	trendValue?: string;
	href?: string;
	iconKey: 'book-open' | 'timer' | 'target' | 'sparkles' | 'youtube';
};

const MOCK_INSIGHTS: InsightFeedItem[] = [
	{
		id: 'lib-pipeline',
		app: 'Library',
		appColor: '#6366f1',
		title: 'Books ready for Ankify',
		summary:
			'Three textbooks finished auto-cut this week. Export decks before your next review session.',
		metric: '3',
		metricLabel: 'books pipeline-complete',
		trend: 'up',
		trendValue: '+2 this week',
		href: '/library',
		iconKey: 'book-open'
	},
	{
		id: 'lib-detect',
		app: 'Library',
		appColor: '#818cf8',
		title: 'Structure step backlog',
		summary: 'Two uploaded PDFs have no chapter tree yet. Run Structure to unlock splitting and cuts.',
		metric: '2',
		metricLabel: 'awaiting detection',
		trend: 'flat',
		trendValue: 'unchanged',
		href: '/library',
		iconKey: 'book-open'
	},
	{
		id: 'tt-focus',
		app: 'TimeTunes',
		appColor: '#f59e0b',
		title: 'Peak focus window',
		summary: 'Your longest uninterrupted blocks cluster between 8–10 PM on weekdays.',
		metric: '2.4h',
		metricLabel: 'avg evening block',
		trend: 'up',
		trendValue: '+18 min',
		href: '/timetunes',
		iconKey: 'timer'
	},
	{
		id: 'hf-streak',
		app: 'HabitForge',
		appColor: '#10b981',
		title: 'Study streak holding',
		summary: 'Daily review habit is active — keep the chain alive with a short Anki session tonight.',
		metric: '12',
		metricLabel: 'day streak',
		trend: 'up',
		trendValue: '+3 days',
		href: '/habitforge',
		iconKey: 'target'
	},
	{
		id: 'coach-gap',
		app: 'CoachPilot',
		appColor: '#8b5cf6',
		title: 'Concept gap flagged',
		summary: 'Recent Q&A sessions show weaker recall on graph algorithms — consider a targeted deck.',
		metric: 'Graphs',
		metricLabel: 'top weak topic',
		trend: 'down',
		trendValue: 'needs review',
		href: '/coachpilot',
		iconKey: 'sparkles'
	},
	{
		id: 'coursito-queue',
		app: 'Coursito',
		appColor: '#ef4444',
		title: 'Lecture notes pending',
		summary: 'One YouTube import finished transcription; flashcard generation is queued.',
		metric: '1',
		metricLabel: 'video in queue',
		trend: 'flat',
		trendValue: 'processing',
		href: '/coursitoagent',
		iconKey: 'youtube'
	}
];

export async function loadInsightFeed(): Promise<InsightFeedItem[]> {
	await new Promise((resolve) => setTimeout(resolve, 150));
	return MOCK_INSIGHTS;
}
