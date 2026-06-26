<script lang="ts">
	import { apiClient } from '$lib/api/client';
	import { books, isLoading, error } from '$lib/tb/stores/books';
	import * as Card from '$lib/components/ui/card/index.js';
	import { Button } from '$lib/components/ui/button/index.js';
	import { Input } from '$lib/components/ui/input/index.js';
	import { Label } from '$lib/components/ui/label/index.js';
	import { Textarea } from '$lib/components/ui/textarea/index.js';
	import * as Select from '$lib/components/ui/select/index.js';
	import { Spinner } from '$lib/components/ui/spinner/index.js';
	import { Alert, AlertDescription } from '$lib/components/ui/alert/index.js';
	import { cn } from '$lib/utils.js';
	import UploadCloud from '@lucide/svelte/icons/upload-cloud';

	interface Props {
		topicId?: number | null;
	}

	let { topicId = null }: Props = $props();

	let dragActive = $state(false);
	let fileInput: HTMLInputElement;

	let uploadTitle = $state('');
	let uploadType = $state('');
	let uploadNotes = $state('');

	// Validates file and uploads it with optional metadata.
	async function handleFileSelect(file: File) {
		if (!file || !file.name.endsWith('.pdf')) {
			error.set('Please select a PDF file');
			return;
		}

		isLoading.set(true);
		error.set(null);

		try {
			const newBook = await apiClient.uploadBook(
				file,
				uploadTitle || undefined,
				uploadType || undefined,
				uploadNotes || undefined,
				topicId ?? undefined
			);

			// Prepend new upload so list UIs reflect the latest action immediately.
			books.update((b) => [newBook, ...b]);

			// Reset optional metadata fields after a successful upload.
			uploadTitle = '';
			uploadType = '';
			uploadNotes = '';
		} catch (err) {
			error.set(err instanceof Error ? err.message : 'Upload failed');
		} finally {
			isLoading.set(false);
		}
	}

	// Entry point for drag-and-drop file upload.
	function handleDrop(e: DragEvent) {
		dragActive = false;
		const file = e.dataTransfer?.files[0];
		if (file) handleFileSelect(file);
	}

	// Entry point for hidden file input upload.
	function handleInputChange(e: Event) {
		const input = e.target as HTMLInputElement;
		const file = input.files?.[0];
		if (file) handleFileSelect(file);
	}
</script>

<Card.Root
	class={cn(
		"rounded-2xl border-2 border-dashed transition-all duration-200",
		dragActive
			? "border-primary bg-primary/5 shadow-lg shadow-primary/10"
			: "border-muted-foreground/25 hover:border-muted-foreground/50"
	)}
	role="region"
	aria-label="File upload drop zone"
	ondragover={(e) => {
		e.preventDefault();
		dragActive = true;
	}}
	ondragleave={() => (dragActive = false)}
	ondrop={(e) => {
		e.preventDefault();
		handleDrop(e);
	}}
>
	<Card.Content class="flex flex-col items-center gap-4 pt-6 pb-6">
		<div
			class={cn(
				"flex size-12 items-center justify-center rounded-full bg-linear-to-br from-primary/10 to-info/10 text-muted-foreground transition-transform duration-200",
				dragActive && "scale-110"
			)}
		>
			<UploadCloud class="size-6" />
		</div>
		<div class="space-y-1 text-center">
			<h3 class="text-lg font-semibold text-foreground">Upload PDF Book</h3>
			<p class="text-sm text-muted-foreground">Drag and drop or click to browse</p>
		</div>

		<input
			bind:this={fileInput}
			type="file"
			accept=".pdf"
			onchange={handleInputChange}
			class="sr-only"
		/>

		<Button
			type="button"
			onclick={() => fileInput?.click()}
			disabled={$isLoading}
		>
			{#if $isLoading}
				<Spinner class="size-4" />
				Uploading...
			{:else}
				Select PDF
			{/if}
		</Button>
		<p class="text-xs text-muted-foreground">Supports PDF files</p>

		<div class="w-full max-w-sm space-y-3 pt-2">
			<div class="space-y-2">
				<Label for="upload-title" class="sr-only">Book title (optional)</Label>
				<Input
					id="upload-title"
					bind:value={uploadTitle}
					placeholder="Book title (optional)"
				/>
			</div>
			<div class="space-y-2">
				<Label for="upload-type" class="sr-only">Type (optional)</Label>
				<Select.Root type="single" bind:value={uploadType}>
					<Select.Trigger id="upload-type" class="w-full">
						{uploadType || 'Type (optional)'}
					</Select.Trigger>
					<Select.Content>
						<Select.Item value="">Type (optional)</Select.Item>
						<Select.Item value="A">Type A</Select.Item>
						<Select.Item value="B">Type B</Select.Item>
						<Select.Item value="R">Type R</Select.Item>
					</Select.Content>
				</Select.Root>
			</div>
			<div class="space-y-2">
				<Label for="upload-notes" class="sr-only">Notes (optional)</Label>
				<Textarea
					id="upload-notes"
					bind:value={uploadNotes}
					placeholder="Notes (optional)"
					rows={2}
					class="resize-none"
				/>
			</div>
		</div>

		{#if $error}
			<Alert variant="destructive" class="w-full max-w-sm">
				<AlertDescription>{$error}</AlertDescription>
			</Alert>
		{/if}
	</Card.Content>
</Card.Root>
