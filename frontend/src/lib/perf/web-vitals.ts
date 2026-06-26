import { browser } from '$app/environment';
import { apiClient } from '$lib/api/client';
import { onCLS, onINP, onLCP, type Metric } from 'web-vitals';

function reportMetric(metric: Metric) {
	const payload = {
		name: metric.name,
		value: metric.value,
		rating: metric.rating,
		id: metric.id,
		navigationType: metric.navigationType,
		path: window.location.pathname
	};

	if (import.meta.env.DEV) {
		console.info('[web-vital]', payload);
		return;
	}

	void apiClient.reportWebVital(payload);
}

/** Register Core Web Vitals collectors (LCP, INP, CLS). Call once from root layout onMount. */
export function initWebVitals() {
	if (!browser) return;

	onLCP(reportMetric);
	onINP(reportMetric);
	onCLS(reportMetric);
}
