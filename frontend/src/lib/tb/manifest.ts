// Textbooks feature manifest — formalizes the existing lib/tb/ module as the
// first registered feature. Contributes Library-surface nav, ⌘K commands, the
// book/chapter entity types, a Home widget, and an AI tool.
import { goto } from '$app/navigation';
import Book from '@lucide/svelte/icons/book';
import Layers from '@lucide/svelte/icons/layers';
import { defineFeature } from '$lib/features/types';

export default defineFeature({
	id: 'tb',
	title: 'Textbooks',
	nav: [{ surface: 'library', label: 'Textbooks', to: '/library', icon: Book }],
	commands: [
		{
			id: 'tb.library',
			title: 'Open Textbooks',
			group: 'Library',
			kind: 'navigation',
			keywords: 'books pdf ingest ankify chapters',
			run: () => goto('/library')
		}
	],
	entities: [
		{ type: 'book', label: 'Book', icon: Book },
		{ type: 'chapter', label: 'Chapter', icon: Layers }
	],
	homeWidgets: ['tb.continue-reading'],
	aiTools: ['tb.summarize-chapter']
});
