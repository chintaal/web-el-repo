export type TtDateRange = 'today' | 'yesterday' | 'week' | 'month';

export function dateRangeBounds(range: TtDateRange): { start: Date; end: Date } {
	const now = new Date();
	if (range === 'today') {
		const start = new Date(now);
		start.setHours(0, 0, 0, 0);
		const end = new Date(now);
		end.setHours(23, 59, 59, 999);
		return { start, end };
	}
	if (range === 'yesterday') {
		const start = new Date(now);
		start.setDate(now.getDate() - 1);
		start.setHours(0, 0, 0, 0);
		const end = new Date(start);
		end.setHours(23, 59, 59, 999);
		return { start, end };
	}
	if (range === 'month') {
		const start = new Date(now.getFullYear(), now.getMonth(), 1);
		const end = new Date(now.getFullYear(), now.getMonth() + 1, 0, 23, 59, 59, 999);
		return { start, end };
	}
	// week — Sunday through Saturday
	const start = new Date(now);
	start.setDate(now.getDate() - now.getDay());
	start.setHours(0, 0, 0, 0);
	const end = new Date(start);
	end.setDate(start.getDate() + 6);
	end.setHours(23, 59, 59, 999);
	return { start, end };
}
