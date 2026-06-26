import { toast as sonnerToast } from 'svelte-sonner';

/**
 * Thin app-level wrapper around svelte-sonner.
 *
 * Centralizing default durations keeps feedback timing consistent
 * while still allowing per-call overrides.
 */
export const toast = {
	success: (msg: string, duration = 3000) => sonnerToast.success(msg, { duration }),
	error: (msg: string, duration = 4000) => sonnerToast.error(msg, { duration }),
	warning: (msg: string, duration = 3500) => sonnerToast.warning(msg, { duration }),
	info: (msg: string, duration = 3000) => sonnerToast.info(msg, { duration }),
	dismiss: (id?: string | number) => sonnerToast.dismiss(id)
};
