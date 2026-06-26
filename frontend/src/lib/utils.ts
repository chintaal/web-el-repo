import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

/**
 * Merge conditional class names and de-duplicate conflicting Tailwind classes.
 */
export function cn(...inputs: ClassValue[]) {
	return twMerge(clsx(inputs));
}

/** Human-readable file size string. Shared across all pages showing book metadata. */
export function formatFileSize(bytes: number): string {
	if (bytes < 1024) return `${bytes} B`;
	if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
	return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Remove an optional `child` prop from a component prop type. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type WithoutChild<T> = T extends { child?: any } ? Omit<T, "child"> : T;
/** Remove an optional `children` prop from a component prop type. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type WithoutChildren<T> = T extends { children?: any } ? Omit<T, "children"> : T;
/** Remove both `child` and `children` helper props from a prop type. */
export type WithoutChildrenOrChild<T> = WithoutChildren<WithoutChild<T>>;
/** Add an optional forwarded DOM element reference to a prop type. */
export type WithElementRef<T, U extends HTMLElement = HTMLElement> = T & { ref?: U | null };
