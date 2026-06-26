<script lang="ts">
  // No source artwork exists for this brand mark (the original PNG was never
  // shipped); render an inline icon badge instead of a 404-ing <img>.
  import Sparkles from '@lucide/svelte/icons/sparkles';

  // `src` is accepted for backwards compatibility with existing call sites
  // but intentionally unused — see note above.
  export let src: string | undefined = undefined;
  export let alt: string = 'CoachPilot logo';
  export let size: number = 40;
  export let showText: boolean = true;
</script>

<a
  href="/coachpilot"
  class="no-underline cursor-pointer flex items-center gap-2 select-none transition-transform hover:scale-105 duration-300"
  target="_blank"
  rel="noopener noreferrer"
  aria-label={alt}
>
  <span
    class="inline-flex shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white"
    style="width: {size}px; height: {size}px;"
  >
    <Sparkles style="width: {size * 0.55}px; height: {size * 0.55}px;" />
  </span>
  {#if showText}
    <span class="text-xl font-semibold text-white hidden sm:block">
      CoachPilot
    </span>
  {/if}
</a>
