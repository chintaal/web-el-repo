/**
 * Browser-side file download helpers.
 *
 * Consolidates the create-link-click-remove pattern used for blob and URL downloads.
 */

/** Create an object URL from a blob, trigger download, and return the URL for cleanup. */
export function triggerBlobDownload(blob: Blob, filename: string): string {
	const objectURL = URL.createObjectURL(blob);
	triggerURLDownload(objectURL, filename);
	return objectURL;
}

/** Trigger a download from an existing URL. */
export function triggerURLDownload(url: string, filename: string): void {
	const a = document.createElement('a');
	a.href = url;
	a.download = filename;
	a.style.display = 'none';
	document.body.appendChild(a);
	a.click();
	a.remove();
}
