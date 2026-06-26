<script lang="ts">
    import { onMount } from 'svelte';
    import { writable } from 'svelte/store';
    import HabitforgeIcon from '$lib/cogito/components/icons/habitforgeIcon.svelte';
    import HabitCard from '$lib/habitforge/components/HabitCard.svelte';
    import StreakOverview from '$lib/habitforge/components/StreakOverview.svelte';
    import ProgressRing from '$lib/habitforge/components/ProgressRing.svelte';
    import type { Habit } from '$lib/habitforge/types.js';
    import { calculateMomentumScore, isCompletedToday } from '$lib/habitforge/types.js';
    import { Button } from '$lib/components/ui/button/index.js';
    import * as Tabs from '$lib/components/ui/tabs/index.js';
    import { Badge } from '$lib/components/ui/badge/index.js';
    import { Skeleton } from '$lib/components/ui/skeleton/index.js';
    import {
        Empty,
        EmptyHeader,
        EmptyMedia,
        EmptyTitle,
        EmptyDescription,
        EmptyContent
    } from '$lib/components/ui/empty/index.js';
    import Target from '@lucide/svelte/icons/target';

    const habits = writable<Habit[]>([
        {
            id: 1,
            name: 'Morning Meditation',
            description: 'Practice mindfulness for 10 minutes',
            cue: 'After brushing teeth',
            action: 'Sit on meditation cushion and use Headspace app',
            reward: 'Cup of coffee after completion',
            streakCount: 5,
            completedDates: [
                new Date(new Date().setDate(new Date().getDate() - 1)),
                new Date(new Date().setDate(new Date().getDate() - 2)),
                new Date(new Date().setDate(new Date().getDate() - 3)),
                new Date(new Date().setDate(new Date().getDate() - 5)),
                new Date(new Date().setDate(new Date().getDate() - 6))
            ],
            targetDays: [0, 1, 2, 3, 4, 5, 6],
            reflections: [
                { date: new Date(new Date().setDate(new Date().getDate() - 7)), text: 'Felt more focused throughout the day' }
            ]
        },
        {
            id: 2,
            name: 'Read 20 Pages',
            description: 'Read non-fiction books',
            cue: 'After dinner',
            action: 'Sit in reading chair with book',
            reward: 'Mark progress in reading journal',
            streakCount: 3,
            completedDates: [
                new Date(new Date().setDate(new Date().getDate() - 1)),
                new Date(new Date().setDate(new Date().getDate() - 2)),
                new Date(new Date().setDate(new Date().getDate() - 3))
            ],
            targetDays: [1, 3, 5],
            reflections: []
        },
        {
            id: 3,
            name: 'Workout',
            description: '30 minute strength training',
            cue: 'Gym clothes laid out night before',
            action: 'Follow planned workout routine',
            reward: 'Protein shake and marking progress',
            streakCount: 0,
            completedDates: [
                new Date(new Date().setDate(new Date().getDate() - 8)),
                new Date(new Date().setDate(new Date().getDate() - 15))
            ],
            targetDays: [0, 2, 4],
            reflections: []
        }
    ]);

    // Selected habit for detailed view
    let selectedHabit = writable<Habit | null>(null);
    
    // UI State
    let activeTab = writable('dashboard');
    let showAddHabitModal = writable(false);
    let showReflectionModal = writable(false);
    let showReviewModal = writable(false);
    let hydrating = $state(true);
    
    // Calculate today's date
    const today = new Date();
    const formattedToday = `${today.toLocaleDateString('en-US', { weekday: 'long' })}, ${today.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })}`;
    
    function toggleHabitCompletion(habitId: number) {
        habits.update(habitsList => {
            return habitsList.map(habit => {
                if (habit.id === habitId) {
                    // Check if we've already completed the habit today
                    const todayString = new Date().toDateString();
                    const alreadyCompletedToday = habit.completedDates.some(date => date.toDateString() === todayString);
                    
                    if (alreadyCompletedToday) {
                        // Remove today from completed dates
                        habit.completedDates = habit.completedDates.filter(date => date.toDateString() !== todayString);
                        habit.streakCount = Math.max(0, habit.streakCount - 1);
                    } else {
                        // Add today to completed dates
                        habit.completedDates.push(new Date());
                        habit.streakCount += 1;
                    }
                }
                return habit;
            });
        });
    }

    onMount(() => {
        // Load data from localStorage if available
        const savedHabits = localStorage.getItem('habitforge-habits');
        if (savedHabits) {
            const parsedHabits = JSON.parse(savedHabits, (key, value) => {
                // Convert date strings back to Date objects
                if (key === 'completedDates' || key === 'date') {
                    return Array.isArray(value) 
                        ? value.map(dateStr => new Date(dateStr))
                        : new Date(value);
                }
                return value;
            });
            habits.set(parsedHabits);
        }

        hydrating = false;

        // Save habits to localStorage whenever they change
        const unsubscribe = habits.subscribe(value => {
            localStorage.setItem('habitforge-habits', JSON.stringify(value));
        });

        return unsubscribe;
    });
</script>

<svelte:head>
    <title>HabitForge | Build Better Habits</title>
</svelte:head>

<div data-accent="violet" class="min-h-full bg-background">
    <header class="shell-header sticky top-0 z-10">
        <div class="mx-auto flex max-w-5xl items-center justify-between gap-4 px-6 py-4">
            <div class="flex items-center gap-3">
                <HabitforgeIcon size={40} />
                <div>
                    <h1 class="font-display text-lg font-semibold tracking-tight text-foreground">HabitForge</h1>
                    <p class="text-xs text-muted-foreground">{formattedToday}</p>
                </div>
            </div>
            <Button onclick={() => ($showAddHabitModal = true)}>Add habit</Button>
        </div>
    </header>

    <main class="mx-auto max-w-5xl px-6 py-8 pb-20" aria-busy={hydrating}>
        {#if hydrating}
            <div class="space-y-6">
                <Skeleton class="h-28 w-full rounded-xl" />
                <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
                    {#each Array(4) as _, i (i)}
                        <Skeleton class="h-36 w-full rounded-xl" />
                    {/each}
                </div>
            </div>
        {:else}
        <Tabs.Root value={$activeTab} onValueChange={(v) => activeTab.set(v)} class="space-y-6">
            <Tabs.List>
                <Tabs.Trigger value="dashboard">Dashboard</Tabs.Trigger>
                <Tabs.Trigger value="weekly">Weekly planner</Tabs.Trigger>
                <Tabs.Trigger value="analytics">Analytics</Tabs.Trigger>
            </Tabs.List>

            <Tabs.Content value="dashboard" class="space-y-6">
                <StreakOverview habits={$habits} />

                <section>
                    <div class="mb-4 flex items-center justify-between">
                        <h2 class="font-display text-sm font-semibold text-foreground">Today's habits</h2>
                        <Badge variant="secondary">{$habits.filter((h) => isCompletedToday(h)).length}/{$habits.length} done</Badge>
                    </div>

                    <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
                        {#each $habits as habit (habit.id)}
                            <HabitCard
                                {habit}
                                onToggle={toggleHabitCompletion}
                                onSelect={(h) => ($selectedHabit = h)}
                            />
                        {/each}
                    </div>

                    {#if $habits.length === 0}
                        <Empty class="border border-dashed bg-muted/20 py-10">
                            <EmptyHeader>
                                <EmptyMedia variant="icon">
                                    <Target class="h-5 w-5" />
                                </EmptyMedia>
                                <EmptyTitle>No habits yet</EmptyTitle>
                                <EmptyDescription>
                                    Add your first habit to start tracking streaks and building momentum.
                                </EmptyDescription>
                            </EmptyHeader>
                            <EmptyContent>
                                <Button size="sm" onclick={() => ($showAddHabitModal = true)}>Add habit</Button>
                            </EmptyContent>
                        </Empty>
                    {/if}
                </section>

                <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
                    <section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
                        <div class="mb-4 flex items-center justify-between">
                            <h2 class="font-display text-sm font-semibold text-foreground">Weekly schedule</h2>
                            <Button variant="link" class="h-auto p-0" onclick={() => ($activeTab = 'weekly')}>View full</Button>
                        </div>
                        <div class="mb-2 grid grid-cols-7 gap-1 text-center">
                            {#each ['S', 'M', 'T', 'W', 'T', 'F', 'S'] as day, i (i)}
                                <div class="text-[10px] text-muted-foreground">{day}</div>
                            {/each}
                        </div>
                        {#each $habits as habit (habit.id)}
                            <div class="mb-3">
                                <p class="mb-1 truncate text-xs font-medium text-foreground">{habit.name}</p>
                                <div class="grid grid-cols-7 gap-1">
                                    {#each Array(7).fill(0).map((_, i) => i) as dayIndex (dayIndex)}
                                        <div class={['h-5 rounded-sm border', habit.targetDays.includes(dayIndex) ? 'border-primary/40 bg-primary/10' : 'border-border/60 bg-muted/30']}></div>
                                    {/each}
                                </div>
                            </div>
                        {/each}
                    </section>

                    <section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
                        <h2 class="mb-4 font-display text-sm font-semibold text-foreground">Habit loop</h2>
                        {#if $habits.length > 0}
                            {@const habit = $habits[0]}
                            <h3 class="mb-3 font-medium text-foreground">{habit.name}</h3>
                            <div class="grid grid-cols-1 gap-2 sm:grid-cols-3">
                                <div class="rounded-lg border border-border/60 bg-muted/30 p-3">
                                    <p class="text-[10px] font-semibold uppercase tracking-wide text-primary">Cue</p>
                                    <p class="mt-1 text-sm">{habit.cue}</p>
                                </div>
                                <div class="rounded-lg border border-border/60 bg-muted/30 p-3">
                                    <p class="text-[10px] font-semibold uppercase tracking-wide text-emerald-600">Action</p>
                                    <p class="mt-1 text-sm">{habit.action}</p>
                                </div>
                                <div class="rounded-lg border border-border/60 bg-muted/30 p-3">
                                    <p class="text-[10px] font-semibold uppercase tracking-wide text-amber-600">Reward</p>
                                    <p class="mt-1 text-sm">{habit.reward}</p>
                                </div>
                            </div>
                        {:else}
                            <p class="text-sm text-muted-foreground">Add a habit to see its loop design.</p>
                        {/if}
                    </section>
                </div>

                <section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
                    <div class="mb-4 flex items-center justify-between">
                        <h2 class="font-display text-sm font-semibold text-foreground">Weekly reflection</h2>
                        <Button size="sm" onclick={() => ($showReflectionModal = true)}>Add reflection</Button>
                    </div>
                    {#if $habits.some((h) => h.reflections?.length)}
                        <div class="space-y-3">
                            {#each $habits as habit (habit.id)}
                                {#each habit.reflections as reflection, i (`${habit.id}-${i}`)}
                                    <div class="rounded-lg border border-border/60 bg-muted/20 p-4">
                                        <div class="mb-1 flex justify-between">
                                            <p class="text-sm font-medium text-foreground">{habit.name}</p>
                                            <p class="text-xs text-muted-foreground">{reflection.date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}</p>
                                        </div>
                                        <p class="text-sm text-muted-foreground">{reflection.text}</p>
                                    </div>
                                {/each}
                            {/each}
                        </div>
                    {:else}
                        <p class="text-sm text-muted-foreground">No reflections yet.</p>
                    {/if}
                </section>

                <section class="rounded-xl border border-primary/20 bg-primary/5 p-6">
                    <h2 class="mb-2 font-display text-sm font-semibold text-foreground">Weekly review</h2>
                    <p class="mb-4 text-sm text-muted-foreground">Insights on progress and suggested improvements.</p>
                    <Button onclick={() => ($showReviewModal = true)}>View weekly review</Button>
                </section>
            </Tabs.Content>

            <Tabs.Content value="weekly">
                <section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
                    <h2 class="mb-6 font-display text-sm font-semibold text-foreground">Weekly planner</h2>
                    <div class="mb-4 grid grid-cols-7 gap-3">
                        {#each ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] as day, index (index)}
                            <div class={['rounded-lg p-2 text-center text-xs', index === new Date().getDay() ? 'bg-primary/10 font-medium text-primary' : 'text-muted-foreground']}>{day}</div>
                        {/each}
                    </div>
                    {#each $habits as habit (habit.id)}
                        <div class="mb-6">
                            <div class="mb-2 flex items-center gap-2">
                                <h3 class="text-sm font-medium text-foreground">{habit.name}</h3>
                                <Badge variant="secondary">{habit.streakCount} day streak</Badge>
                            </div>
                            <div class="grid grid-cols-7 gap-3">
                                {#each Array(7).fill(0).map((_, i) => i) as dayIndex (dayIndex)}
                                    <div class={['flex min-h-16 flex-col items-center justify-center rounded-lg border p-2', habit.targetDays.includes(dayIndex) ? 'border-primary/40 bg-primary/5' : 'border-border']}>
                                        {#if habit.targetDays.includes(dayIndex)}
                                            <div class="mb-1 h-3 w-3 rounded-full bg-primary"></div>
                                            <span class="text-[10px] text-muted-foreground">Scheduled</span>
                                        {:else}
                                            <div class="mb-1 h-3 w-3 rounded-full border border-muted-foreground/40"></div>
                                        {/if}
                                    </div>
                                {/each}
                            </div>
                        </div>
                    {/each}
                </section>
            </Tabs.Content>

            <Tabs.Content value="analytics">
                <section class="rounded-xl border border-border bg-card p-6 shadow-[var(--shadow-xs)]">
                    <h2 class="mb-6 font-display text-sm font-semibold text-foreground">Habit analytics</h2>
                    <div class="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
                        {#each $habits as habit (habit.id)}
                            <div class="flex flex-col items-center rounded-lg border border-border/60 bg-muted/20 p-4">
                                <ProgressRing
                                    progress={calculateMomentumScore(habit)}
                                    size={96}
                                    strokeWidth={8}
                                    label="{calculateMomentumScore(habit)}%"
                                    sublabel={habit.name}
                                />
                            </div>
                        {/each}
                    </div>
                    <p class="text-center text-sm text-muted-foreground">Momentum score combines streaks, reflections, and completion history.</p>
                </section>
            </Tabs.Content>
        </Tabs.Root>
        {/if}
    </main>
</div>

<!-- Modals -->
<!-- Add Habit Modal - Feature 5: Trigger → Action → Reward Tracker -->
{#if $showAddHabitModal}
    <div class="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4">
        <div class="bg-gray-800 rounded-xl border border-gray-700 shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            <div class="p-6">
                <div class="flex justify-between items-center mb-6">
                    <h2 class="text-xl font-bold">Create New Habit</h2>
                    <button 
                        class="text-gray-400 hover:text-white"
                        on:click={() => $showAddHabitModal = false}
                    >
                        <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                
                <!-- Habit Form -->
                <form on:submit|preventDefault={() => {
                    habits.update(habitsList => {
                        const newHabit = {
                            id: habitsList.length > 0 ? Math.max(...habitsList.map(h => h.id)) + 1 : 1,
                            name: document.getElementById('habit-name').value,
                            description: document.getElementById('habit-description').value,
                            cue: document.getElementById('habit-cue').value,
                            action: document.getElementById('habit-action').value,
                            reward: document.getElementById('habit-reward').value,
                            streakCount: 0,
                            completedDates: [],
                            targetDays: Array.from(document.querySelectorAll('input[name="targetDays"]:checked')).map(el => parseInt(el.value)),
                            reflections: []
                        };
                        return [...habitsList, newHabit];
                    });
                    $showAddHabitModal = false;
                }}>
                    <div class="space-y-4">
                        <!-- Basic Info -->
                        <div>
                            <label for="habit-name" class="block text-sm font-medium text-gray-300 mb-1">Habit Name</label>
                            <input 
                                type="text" 
                                id="habit-name" 
                                class="w-full bg-gray-700 border-gray-600 rounded-md text-white px-3 py-2" 
                                placeholder="e.g. Morning Meditation"
                                required
                            />
                        </div>
                        
                        <div>
                            <label for="habit-description" class="block text-sm font-medium text-gray-300 mb-1">Description</label>
                            <textarea 
                                id="habit-description" 
                                rows="2" 
                                class="w-full bg-gray-700 border-gray-600 rounded-md text-white px-3 py-2" 
                                placeholder="Brief description of your habit"
                            ></textarea>
                        </div>
                        
                        <!-- Habit Loop (Cue, Action, Reward) -->
                        <div class="border-t border-gray-700 pt-4 mt-6">
                            <h3 class="text-lg font-medium mb-4">Habit Loop Design</h3>
                            
                            <div>
                                <label for="habit-cue" class="block text-sm font-medium text-indigo-400 mb-1">Cue (What triggers this habit?)</label>
                                <input 
                                    type="text" 
                                    id="habit-cue" 
                                    class="w-full bg-gray-700 border-gray-600 rounded-md text-white px-3 py-2" 
                                    placeholder="e.g. After brushing teeth"
                                    required
                                />
                                <p class="text-xs text-gray-400 mt-1">The cue is what reminds you to perform the habit</p>
                            </div>
                            
                            <div class="mt-4">
                                <label for="habit-action" class="block text-sm font-medium text-green-400 mb-1">Action (What will you do?)</label>
                                <input 
                                    type="text" 
                                    id="habit-action" 
                                    class="w-full bg-gray-700 border-gray-600 rounded-md text-white px-3 py-2" 
                                    placeholder="e.g. Meditate for 10 minutes"
                                    required
                                />
                                <p class="text-xs text-gray-400 mt-1">Be specific about the exact action you'll take</p>
                            </div>
                            
                            <div class="mt-4">
                                <label for="habit-reward" class="block text-sm font-medium text-amber-400 mb-1">Reward (How will you reinforce this habit?)</label>
                                <input 
                                    type="text" 
                                    id="habit-reward" 
                                    class="w-full bg-gray-700 border-gray-600 rounded-md text-white px-3 py-2" 
                                    placeholder="e.g. Cup of coffee after completion"
                                    required
                                />
                                <p class="text-xs text-gray-400 mt-1">The reward helps your brain associate positive feelings with this habit</p>
                            </div>
                        </div>
                        
                        <!-- Weekly Schedule -->
                        <div class="border-t border-gray-700 pt-4 mt-6">
                            <h3 class="text-lg font-medium mb-4">Weekly Schedule</h3>
                            <p class="text-sm text-gray-400 mb-4">Select the days you want to perform this habit:</p>
                            
                            <div class="grid grid-cols-7 gap-2">
                                {#each ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] as day, i}
                                    <label class="flex flex-col items-center">
                                        <input type="checkbox" name="targetDays" value={i} class="sr-only peer" />
                                        <div class="w-10 h-10 rounded-lg flex items-center justify-center cursor-pointer border border-gray-600 peer-checked:bg-indigo-600 peer-checked:border-indigo-500 transition-colors">
                                            {day}
                                        </div>
                                    </label>
                                {/each}
                            </div>
                        </div>
                    </div>
                    
                    <div class="mt-8 flex justify-end gap-3">
                        <button 
                            type="button"
                            class="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-md text-sm font-medium transition-colors"
                            on:click={() => $showAddHabitModal = false}
                        >
                            Cancel
                        </button>
                        <button 
                            type="submit"
                            class="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-md text-sm font-medium transition-colors"
                        >
                            Create Habit
                        </button>
                    </div>
                </form>
            </div>
        </div>
    </div>
{/if}

<!-- Reflection Modal - Feature 3: Reflection Prompts -->
{#if $showReflectionModal}
    <div class="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4">
        <div class="bg-gray-800 rounded-xl border border-gray-700 shadow-xl max-w-xl w-full max-h-[90vh] overflow-y-auto">
            <div class="p-6">
                <div class="flex justify-between items-center mb-6">
                    <h2 class="text-xl font-bold">Habit Reflection</h2>
                    <button 
                        class="text-gray-400 hover:text-white"
                        on:click={() => $showReflectionModal = false}
                    >
                        <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                
                <!-- Reflection Form -->
                <form on:submit|preventDefault={() => {
                    const habitId = parseInt(document.getElementById('reflection-habit').value);
                    const reflectionText = document.getElementById('reflection-text').value;
                    
                    habits.update(habitsList => {
                        return habitsList.map(habit => {
                            if (habit.id === habitId) {
                                habit.reflections = [
                                    { date: new Date(), text: reflectionText },
                                    ...(habit.reflections || [])
                                ];
                            }
                            return habit;
                        });
                    });
                    $showReflectionModal = false;
                }}>
                    <div class="space-y-4">
                        <!-- Habit Selection -->
                        <div>
                            <label for="reflection-habit" class="block text-sm font-medium text-gray-300 mb-1">Select Habit</label>
                            <select 
                                id="reflection-habit" 
                                class="w-full bg-gray-700 border-gray-600 rounded-md text-white px-3 py-2" 
                                required
                            >
                                {#each $habits as habit}
                                    <option value={habit.id}>{habit.name}</option>
                                {/each}
                            </select>
                        </div>
                        
                        <!-- Reflection Prompts -->
                        <div class="bg-gray-700/30 rounded-lg p-4 my-4">
                            <p class="text-sm font-medium mb-2">Reflection Prompts:</p>
                            <ul class="text-sm text-gray-300 space-y-2">
                                <li>• What worked well with this habit?</li>
                                <li>• What challenges did you face?</li>
                                <li>• How could you improve your habit performance?</li>
                                <li>• How did this habit make you feel?</li>
                            </ul>
                        </div>
                        
                        <!-- Reflection Text -->
                        <div>
                            <label for="reflection-text" class="block text-sm font-medium text-gray-300 mb-1">Your Reflection</label>
                            <textarea 
                                id="reflection-text" 
                                rows="5" 
                                class="w-full bg-gray-700 border-gray-600 rounded-md text-white px-3 py-2" 
                                placeholder="Share your thoughts and insights about this habit..."
                                required
                            ></textarea>
                        </div>
                    </div>
                    
                    <div class="mt-6 flex justify-end gap-3">
                        <button 
                            type="button"
                            class="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-md text-sm font-medium transition-colors"
                            on:click={() => $showReflectionModal = false}
                        >
                            Cancel
                        </button>
                        <button 
                            type="submit"
                            class="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-md text-sm font-medium transition-colors"
                        >
                            Save Reflection
                        </button>
                    </div>
                </form>
            </div>
        </div>
    </div>
{/if}

<!-- Weekly Review Modal - Feature 10: Automatic Habit Review -->
{#if $showReviewModal}
    <div class="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4">
        <div class="bg-gray-800 rounded-xl border border-gray-700 shadow-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto">
            <div class="p-6">
                <div class="flex justify-between items-center mb-6">
                    <h2 class="text-xl font-bold">Weekly Habit Review</h2>
                    <button 
                        class="text-gray-400 hover:text-white"
                        on:click={() => $showReviewModal = false}
                    >
                        <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
                
                <!-- Weekly Summary -->
                <div class="mb-8">
                    <div class="bg-indigo-900/30 rounded-xl p-5 border border-indigo-800 mb-6">
                        <h3 class="text-lg font-semibold mb-3">Summary: April 5 - April 12, 2025</h3>
                        
                        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
                            <div class="bg-gray-800/50 rounded-lg p-4 text-center">
                                <p class="text-3xl font-bold text-green-500">78%</p>
                                <p class="text-sm text-gray-400">Habit Completion Rate</p>
                            </div>
                            
                            <div class="bg-gray-800/50 rounded-lg p-4 text-center">
                                <p class="text-3xl font-bold text-amber-500">5</p>
                                <p class="text-sm text-gray-400">Day Best Streak</p>
                            </div>
                            
                            <div class="bg-gray-800/50 rounded-lg p-4 text-center">
                                <p class="text-3xl font-bold text-indigo-500">3</p>
                                <p class="text-sm text-gray-400">Reflections Written</p>
                            </div>
                        </div>
                        
                        <div class="bg-gray-800/50 rounded-lg p-4">
                            <p class="font-medium mb-2">Key Insights:</p>
                            <ul class="text-gray-300 space-y-1">
                                <li>• You hit 78% of your goals this week - great job!</li>
                                <li>• Morning Meditation has a 5-day streak - keep it going!</li>
                                <li>• You missed your Workout habit 2 times - maybe adjust the schedule?</li>
                                <li>• Your reflections mention feeling more focused - mindfulness is working!</li>
                            </ul>
                        </div>
                    </div>
                </div>
                
                <!-- Habit Breakdown -->
                <h3 class="text-lg font-semibold mb-3">Habit Breakdown</h3>
                
                {#each $habits as habit}
                    <div class="mb-4 p-4 bg-gray-700/30 rounded-lg">
                        <div class="flex justify-between">
                            <div>
                                <h4 class="font-medium">{habit.name}</h4>
                                <p class="text-sm text-gray-400">{habit.description}</p>
                            </div>
                            <div class="text-right">
                                <p class="text-lg font-bold">
                                    {Math.round((habit.completedDates.filter(date => {
                                        const sevenDaysAgo = new Date();
                                        sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);
                                        return date > sevenDaysAgo;
                                    }).length / 7) * 100)}%
                                </p>
                                <p class="text-xs text-gray-400">completion</p>
                            </div>
                        </div>
                        
                        <!-- Last 7 days grid -->
                        <div class="mt-3">
                            <p class="text-xs text-gray-400 mb-1">Last 7 days:</p>
                            <div class="flex gap-1">
                                {#each Array(7).fill(0).map((_, i) => {
                                    const date = new Date();
                                    date.setDate(date.getDate() - (6 - i));
                                    return {
                                        date: date,
                                        completed: habit.completedDates.some(d => d.toDateString() === date.toDateString())
                                    };
                                }) as day, i}
                                    <div class="w-8 h-8 rounded-md flex items-center justify-center text-xs {day.completed ? 'bg-green-700' : 'bg-gray-800'}" title={day.date.toLocaleDateString()}>
                                        {day.date.getDate()}
                                    </div>
                                {/each}
                            </div>
                        </div>
                    </div>
                {/each}
                
                <!-- Next Week Goals -->
                <div class="mt-8 bg-indigo-900/30 rounded-lg p-5 border border-indigo-800">
                    <h3 class="text-lg font-semibold mb-3">Next Week's Goals</h3>
                    <ul class="space-y-3">
                        <li class="flex items-start gap-3">
                            <div class="flex-shrink-0 w-5 h-5 rounded-full bg-indigo-600 flex items-center justify-center text-xs">1</div>
                            <p>Increase your "Morning Meditation" streak to 10 days</p>
                        </li>
                        <li class="flex items-start gap-3">
                            <div class="flex-shrink-0 w-5 h-5 rounded-full bg-indigo-600 flex items-center justify-center text-xs">2</div>
                            <p>Write at least 2 reflections for "Read 20 Pages" habit</p>
                        </li>
                        <li class="flex items-start gap-3">
                            <div class="flex-shrink-0 w-5 h-5 rounded-full bg-indigo-600 flex items-center justify-center text-xs">3</div>
                            <p>Try habit stacking: Add "Drink water" after your "Workout" habit</p>
                        </li>
                    </ul>
                </div>
                
                <div class="mt-6 flex justify-end">
                    <button 
                        class="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 rounded-md text-sm font-medium transition-colors"
                        on:click={() => $showReviewModal = false}
                    >
                        Close Review
                    </button>
                </div>
            </div>
        </div>
    </div>
{/if}

<style>
    /* Additional custom styles could go here if needed */
</style>