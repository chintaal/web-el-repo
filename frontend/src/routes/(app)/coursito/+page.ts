import type { PageLoad } from './$types';
import { metrics, mlTrack, platforms, reviews } from '$lib/cogito/data/coursitoLanding';

export const load: PageLoad = () => {
	return { mlTrack, reviews, platforms, metrics };
};
