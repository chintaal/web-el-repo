<script lang="ts">
  // No source artwork exists for this brand mark (the original PNG was never
  // shipped); render an inline icon badge instead of a 404-ing <img>.
  import Youtube from '@lucide/svelte/icons/youtube';

  export let src: string | undefined = undefined;
  export let alt: string = 'Coursito icon';
  export let size: number = 40;
  export let showText: boolean = true;
</script>

<a
  href="/coursito"
  class="no-underline cursor-pointer flex items-center gap-2 select-none transition-transform hover:scale-105 duration-300"
  aria-label={alt}
>
  <span
    class="inline-flex shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-rose-500 to-purple-600 text-white"
    style="width: {size}px; height: {size}px;"
  >
    <Youtube style="width: {size * 0.55}px; height: {size * 0.55}px;" />
  </span>
  {#if showText}
    <span class="text-xl font-semibold text-white hidden sm:block">
      Coursito
    </span>
  {/if}
</a>
