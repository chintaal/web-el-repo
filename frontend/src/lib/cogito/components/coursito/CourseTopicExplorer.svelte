<script>
  import Search from '@lucide/svelte/icons/search';
  import CourseCard from './CourseCard.svelte';
  import TopicHierarchy from './TopicHierarchy.svelte';
  import PrerequisiteMap from './PrerequisiteMap.svelte';

  /**
   * @typedef {{
   *   id: string,
   *   title: string,
   *   platform: string,
   *   duration: string,
   *   alsScore: number,
   *   rating: number,
   *   reviewCount: number,
   *   level?: string,
   *   topics?: string[],
   *   highlight?: string,
   *   topicIds?: string[]
   * }} Course
   */

  /** @type {{ trackTitle: string, trackDescription?: string, courses: Course[], topics: Array<{ id: string, title: string, duration?: string, completed?: boolean, children?: unknown[] }>, graphNodes: Array<{ id: string, label: string, level?: number }>, graphEdges: Array<{ from: string, to: string }> }} */
  let {
    trackTitle,
    trackDescription = '',
    courses = [],
    topics = [],
    graphNodes = [],
    graphEdges = []
  } = $props();

  let selectedTopicId = $state('');
  let searchQuery = $state('');

  const filteredCourses = $derived(
    courses.filter((course) => {
      const matchesSearch =
        !searchQuery.trim() ||
        course.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
        course.platform.toLowerCase().includes(searchQuery.toLowerCase());

      const matchesTopic =
        !selectedTopicId ||
        course.topicIds?.includes(selectedTopicId) ||
        course.topics?.some((t) => t.toLowerCase().includes(selectedTopicId.replace(/-/g, ' ')));

      return matchesSearch && matchesTopic;
    })
  );

  /** @param {string} id */
  function selectTopic(id) {
    selectedTopicId = selectedTopicId === id ? '' : id;
  }
</script>

<section class="course-topic-explorer space-y-6">
  <div class="text-center md:text-left">
    <h2 class="font-display text-2xl font-bold text-foreground md:text-3xl">{trackTitle}</h2>
    {#if trackDescription}
      <p class="mt-2 max-w-2xl text-muted-foreground">{trackDescription}</p>
    {/if}
  </div>

  <div class="grid gap-6 lg:grid-cols-5">
    <!-- Graph + hierarchy column -->
    <div class="space-y-4 lg:col-span-2">
      <PrerequisiteMap
        nodes={graphNodes}
        edges={graphEdges}
        selectedId={selectedTopicId}
        onSelect={selectTopic}
      />
      <TopicHierarchy topics={topics} selectedId={selectedTopicId} onSelect={selectTopic} />
    </div>

    <!-- Course list column -->
    <div class="lg:col-span-3">
      <div class="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div class="relative flex-1">
          <Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            type="search"
            bind:value={searchQuery}
            placeholder="Filter courses…"
            class="h-10 w-full rounded-lg border border-input bg-background pl-9 pr-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
        </div>
        {#if selectedTopicId}
          <button
            type="button"
            class="shrink-0 rounded-lg border border-border px-3 py-2 text-xs font-semibold text-muted-foreground hover:bg-muted"
            onclick={() => (selectedTopicId = '')}
          >
            Clear topic filter
          </button>
        {/if}
      </div>

      {#if selectedTopicId}
        <p class="mb-3 text-xs text-muted-foreground">
          Showing courses related to selected topic
        </p>
      {/if}

      <div class="grid gap-4 sm:grid-cols-2">
        {#each filteredCourses as course (course.id)}
          <CourseCard
            title={course.title}
            platform={course.platform}
            duration={course.duration}
            alsScore={course.alsScore}
            rating={course.rating}
            reviewCount={course.reviewCount}
            level={course.level}
            topics={course.topics}
            highlight={course.highlight}
            selected={selectedTopicId !== '' && course.topicIds?.includes(selectedTopicId)}
            onclick={() => selectTopic(course.topicIds?.[0] ?? '')}
          />
        {:else}
          <div class="col-span-full rounded-xl border border-dashed border-border py-12 text-center text-muted-foreground">
            No courses match your filters.
          </div>
        {/each}
      </div>
    </div>
  </div>
</section>
