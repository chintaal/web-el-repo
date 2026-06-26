<script lang="ts">
  // No source artwork exists for this brand mark (the original PNG was never
  // shipped); render an inline icon badge instead of a 404-ing <img>.
  import Timer from '@lucide/svelte/icons/timer';

  export let src: string | undefined = undefined;
  export let alt: string = 'TimeTunes logo';
  export let size: number = 40;
  export let showText: boolean = false;
  export let textColor: string = 'text-white';
</script>

<a
  href="/timetunes"
  class="no-underline cursor-pointer flex items-center gap-2 select-none transition-transform hover:scale-105 duration-300"
  aria-label={alt}
>
  <span
    class="inline-flex shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-amber-500 to-orange-600 text-white"
    style="width: {size}px; height: {size}px;"
  >
    <Timer style="width: {size * 0.55}px; height: {size * 0.55}px;" />
  </span>
  {#if showText}
    <span class={`text-xl font-semibold ${textColor} hidden sm:block`}>
      TimeTunes
    </span>
  {/if}
</a>
