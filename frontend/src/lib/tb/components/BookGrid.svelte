<script lang="ts">
	import type { Book } from '$lib/api/client';
	import { apiClient } from '$lib/api/client';
	import { toast } from '$lib/stores/toast';
	import { goto } from '$app/navigation';
	import * as Card from '$lib/components/ui/card/index.js';
	import { Badge } from '$lib/components/ui/badge/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import * as AlertDialog from '$lib/components/ui/alert-dialog/index.js';
	import {
		Empty,
		EmptyHeader,
		EmptyTitle,
		EmptyDescription
	} from '$lib/components/ui/empty/index.js';
	import Scissors from '@lucide/svelte/icons/scissors';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import FileText from '@lucide/svelte/icons/file-text';

	interface Props {
		books: Book[];
		onBookSelect?: (book: Book) => void;
		onBookDelete?: (bookId: number) => void;
	}

	let { books = [], onBookSelect, onBookDelete }: Props = $props();
	let deleteTarget = $state<Book | null>(null);

	function formatFileSize(bytes: number): string {
		if (bytes < 1024) return bytes + ' B';
		if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
		return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
	}

	function formatDate(dateString: string): string {
		return new Date(dateString).toLocaleDateString();
	}

	function formatRelativeDate(dateString: string): string {
		const now = new Date();
		const date = new Date(dateString);
		const diffMs = now.getTime() - date.getTime();
		const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

		if (diffDays === 0) return 'Today';
		if (diffDays === 1) return '1 day ago';
		if (diffDays < 7) return `${diffDays} days ago`;
		return formatDate(dateString);
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		const bookId = deleteTarget.id;
		deleteTarget = null;
		try {
			await apiClient.deleteBook(bookId);
			onBookDelete?.(bookId);
			toast.success('Book deleted');
		} catch {
			toast.error('Failed to delete book');
		}
	}
</script>

<div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
	{#each books as book (book.id)}
		<Card.Root
			class="cursor-pointer hover:-translate-y-0.5 hover:shadow-lg active:scale-[0.98] transition-all duration-200"
			onclick={() => onBookSelect?.(book)}
			onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onBookSelect?.(book))}
			role="button"
			tabindex={0}
		>
			<Card.Header class="flex flex-row items-start gap-3 space-y-0 pb-2">
				<div class="flex size-12 shrink-0 items-center justify-center rounded-lg bg-linear-to-br from-primary/15 to-info/10 text-primary">
					<FileText class="size-6" />
				</div>
				<div class="flex-1 min-w-0 space-y-1">
					<Card.Title class="line-clamp-1 text-base" style="font-family: var(--font-display);">{book.title}</Card.Title>
					<div class="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
						<span>{book.total_pages} pages</span>
						<span>·</span>
						<span>{formatFileSize(book.file_size)}</span>
						{#if book.type}
							<Badge variant="secondary" class="text-xs">{book.type}</Badge>
						{/if}
					</div>
				</div>
			</Card.Header>
			<Card.Footer class="flex items-center justify-between border-t pt-3">
				<span class="text-xs text-muted-foreground">{formatRelativeDate(book.created_at)}</span>
				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<!-- svelte-ignore a11y_click_events_have_key_events -->
				<div class="flex gap-1" onclick={(e) => e.stopPropagation()}>
					<Button
						variant="ghost"
						size="icon"
						class="size-8"
						title="Open in PDF Cutter"
						onclick={(e) => {
							e.stopPropagation();
							goto(`/tb/books/${book.id}/pdf-cutter`);
						}}
					>
						<Scissors class="size-4" />
					</Button>
					<Button
						variant="ghost"
						size="icon"
						class="size-8 text-destructive hover:text-destructive"
						title="Delete book"
						onclick={(e) => {
							e.stopPropagation();
							deleteTarget = book;
						}}
					>
						<Trash2 class="size-4" />
					</Button>
				</div>
			</Card.Footer>
		</Card.Root>
	{/each}
</div>

{#if books.length === 0}
	<Empty class="py-12">
		<EmptyHeader>
			<EmptyTitle>No books yet</EmptyTitle>
			<EmptyDescription>Upload a PDF to get started.</EmptyDescription>
		</EmptyHeader>
	</Empty>
{/if}

<AlertDialog.Root
	open={deleteTarget !== null}
	onOpenChange={(o) => {
		if (!o) deleteTarget = null;
	}}
>
	<AlertDialog.Content>
		<AlertDialog.Header>
			<AlertDialog.Title>Delete book?</AlertDialog.Title>
			<AlertDialog.Description>
				This will permanently delete "{deleteTarget?.title ?? ''}". This action cannot be undone.
			</AlertDialog.Description>
		</AlertDialog.Header>
		<AlertDialog.Footer>
			<AlertDialog.Cancel>Cancel</AlertDialog.Cancel>
			<AlertDialog.Action
				class="bg-destructive text-destructive-foreground hover:bg-destructive/90"
				onclick={confirmDelete}
			>
				Delete
			</AlertDialog.Action>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
