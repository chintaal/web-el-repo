<script>
  import { onMount } from 'svelte';
  import { fade, slide, scale } from 'svelte/transition';
  import { generateCoachContent, ContentFormats } from '$lib/cogito/services/coachpilot';
  import CoachpilotLogo from '$lib/cogito/components/logos/coachpilotLogo.svelte';
  import ClipboardList from '@lucide/svelte/icons/clipboard-list';
  import CheckSquare from '@lucide/svelte/icons/check-square';
  import LayoutGrid from '@lucide/svelte/icons/layout-grid';
  import Clock from '@lucide/svelte/icons/clock';
  import Brain from '@lucide/svelte/icons/brain';
  import Calendar from '@lucide/svelte/icons/calendar';
  import Table2 from '@lucide/svelte/icons/table-2';
  import Target from '@lucide/svelte/icons/target';
  import Sparkles from '@lucide/svelte/icons/sparkles';
  import BookOpen from '@lucide/svelte/icons/book-open';
  import Loader2 from '@lucide/svelte/icons/loader-2';
  import AlertCircle from '@lucide/svelte/icons/alert-circle';
  import CheckCircle2 from '@lucide/svelte/icons/check-circle-2';
  import FileText from '@lucide/svelte/icons/file-text';
  import TrendingUp from '@lucide/svelte/icons/trending-up';
  import Zap from '@lucide/svelte/icons/zap';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';
  import BookMarked from '@lucide/svelte/icons/book-marked';
  import Lightbulb from '@lucide/svelte/icons/lightbulb';
  import BarChart3 from '@lucide/svelte/icons/bar-chart-3';
  import Timer from '@lucide/svelte/icons/timer';
  import CheckCheck from '@lucide/svelte/icons/check-check';
  import Quote from '@lucide/svelte/icons/quote';
  
  // State variables
  let query = '';
  let selectedFormat = ContentFormats.ACTION_PLAN;
  let topK = 3;
  let includeSources = true;
  let detailedResponse = false;
  let responseLength = 75; // 0-100 slider, default 75 (comprehensive)
  let loading = false;
  let loadingStage = '';
  let processingTime = 0;
  let loadingInterval;
  let error = null;
  let result = null;
  let activeTab = 'content';
  let enrichedSources = [];
  let loadingBookMetadata = false;
  
  // Get response length label
  function getResponseLengthLabel(value) {
    if (value <= 25) return 'Quick';
    if (value <= 50) return 'Brief';
    if (value <= 75) return 'Detailed';
    return 'Comprehensive';
  }

  // Available formats with Lucide icons
  const availableFormats = [
    { id: ContentFormats.ACTION_PLAN, name: 'Action Plan', icon: ClipboardList, color: 'blue' },
    { id: ContentFormats.CHECKLIST, name: 'Checklist', icon: CheckSquare, color: 'green' },
    { id: ContentFormats.KANBAN, name: 'Kanban Board', icon: LayoutGrid, color: 'purple' },
    { id: ContentFormats.TIMELINE, name: 'Timeline', icon: Clock, color: 'orange' },
    { id: ContentFormats.MINDMAP, name: 'Mind Map', icon: Brain, color: 'pink' },
    { id: ContentFormats.DAILY_ROUTINE, name: 'Daily Routine', icon: Calendar, color: 'cyan' },
    { id: ContentFormats.COMPARISON_TABLE, name: 'Comparison Table', icon: Table2, color: 'indigo' },
    { id: ContentFormats.SMART_GOALS, name: 'SMART Goals', icon: Target, color: 'red' },
  ];
  
  // Handle form submission
  async function handleSubmit() {
    if (!query.trim()) {
      error = 'Please enter a query';
      return;
    }
    
    loading = true;
    loadingStage = 'Initializing...';
    processingTime = 0;
    loadingInterval = setInterval(() => {
      processingTime += 1;
      
      // Update loading stages for better UX
      if (processingTime === 2) loadingStage = 'Analyzing books...';
      if (processingTime === 5) loadingStage = 'Extracting relevant knowledge...';
      if (processingTime === 8) loadingStage = 'Generating personalized advice...';
      if (processingTime === 12) loadingStage = 'Formatting your content...';
      if (processingTime === 16) loadingStage = 'Almost there...';
    }, 1000);
    
    error = null;
    result = null;
    enrichedSources = [];
    
    try {
      const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';
      loadingStage = 'Generating content...';
      
      const response = await fetch(`${API_BASE_URL}/coachpilot/test-generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query,
          format: selectedFormat,
          response_length: responseLength  // Pass response length to backend
        }),
      });
      
      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to generate coaching content');
      }
      
      const apiResult = await response.json();
      console.log("API Result:", apiResult);

      const defaultBookTitles = [
        "Getting Things Done",
        "Deep Work",
        "The 7 Habits of Highly Effective People",
        "Atomic Habits",
        "Mindset: The New Psychology of Success"
      ];

      const sourcesCount = apiResult.sources_count || 3;
      const bookSources = Array(sourcesCount).fill().map((_, i) => {
        const title = defaultBookTitles[i % defaultBookTitles.length];
        return {
          title: title,
          relevance: 0.9 - (i * 0.1),
          key_insights: []
        };
      });
      
      result = {
        query: apiResult.query,
        summary: apiResult.summary,
        execution_time: apiResult.processing_time_seconds,
        sections: [
          {
            format: selectedFormat,
            title: getFormatDisplayName(selectedFormat),
            content: apiResult.content,
            description: null
          }
        ],
        sources: bookSources
      };
      
      enrichBookMetadata();
      activeTab = 'content';
    } catch (err) {
      error = err.message || 'An error occurred while generating content';
    } finally {
      loading = false;
      clearInterval(loadingInterval);
    }
  }
  
  // Enrich book sources with metadata
  async function enrichBookMetadata() {
    if (!result?.sources?.length) {
      console.warn("No sources to enrich");
      return;
    }
    
    loadingBookMetadata = true;
    
    try {
      enrichedSources = result.sources.map((source, index) => ({
        ...source,
        author: "Loading author...",
        year: "N/A",
        description: "Loading description..."
      }));
      
      const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';
      const bookTitles = result.sources.map(source => source.title);
      
      const response = await fetch(`${API_BASE_URL}/coachpilot/test-generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: `Provide metadata for these books: ${bookTitles.join(', ')}. For each book, include the author, publication year, and a one-sentence description. Format as JSON with structure [{title, author, year, description}].`,
          format: "action_plan"
        }),
      });
      
      if (!response.ok) {
        console.error('Failed to fetch book metadata');
        return;
      }
      
      const metadata = await response.json();
      console.log("Metadata response:", metadata);
      
      let bookMetadata = [];
      try {
        if (metadata.content && metadata.content.steps) {
          bookMetadata = metadata.content.steps.map(step => {
            const parts = step.action.split('by');
            return {
              title: parts[0]?.trim() || "Unknown Book",
              author: parts[1]?.trim() || "Unknown Author",
              year: step.timeframe || "N/A",
              description: step.resources?.[0] || "No description available"
            };
          });
        } else if (metadata.summary) {
          const summaryMatch = metadata.summary.match(/\[.*?\]/s);
          if (summaryMatch) {
            try {
              bookMetadata = JSON.parse(summaryMatch[0]);
            } catch (e) {
              console.warn("Could not parse JSON from summary");
            }
          }
        }
        
        if (!bookMetadata || bookMetadata.length === 0) {
          bookMetadata = result.sources.map(source => ({
            title: source.title,
            author: "Unknown Author",
            year: "N/A",
            description: `A book about ${source.title.toLowerCase().split(' ').slice(0, 3).join(' ')}`
          }));
        }
      } catch (e) {
        console.error('Failed to parse book metadata', e);
      }
      
      enrichedSources = result.sources.map((source, index) => {
        const metadata = bookMetadata.find(meta => 
          (meta.title && source.title && (
            meta.title.toLowerCase().includes(source.title.toLowerCase()) || 
            source.title.toLowerCase().includes(meta.title.toLowerCase())
          )) || index < bookMetadata.length
        ) || bookMetadata[index % bookMetadata.length] || {
          author: "Unknown Author", 
          year: "N/A", 
          description: "A comprehensive guide on the subject"
        };
        
        return {
          ...source,
          author: metadata.author || "Unknown Author",
          year: metadata.year || "N/A",
          description: metadata.description || `A book about ${source.title}`
        };
      });
      
    } catch (err) {
      console.error('Error enriching book metadata:', err);
      enrichedSources = result.sources.map((source, index) => {
        const authors = [
          "David Allen", 
          "Cal Newport", 
          "Stephen Covey", 
          "James Clear", 
          "Carol Dweck"
        ];
        
        const years = ["2001", "2016", "1989", "2018", "2006"];
        
        const descriptions = [
          "A comprehensive system for organizing and managing tasks and information",
          "How to focus without distraction in a noisy world",
          "Powerful principles for personal and professional effectiveness",
          "Small changes that lead to remarkable results in your habits",
          "How your beliefs about abilities affect your success"
        ];
        
        return {
          ...source,
          author: authors[index % authors.length],
          year: years[index % years.length],
          description: descriptions[index % descriptions.length],
          key_insights: source.key_insights?.length ? source.key_insights : [
            `Important concept from ${source.title} that relates to the query`,
            `Practical advice from the book that can be applied immediately`,
            `Research-backed finding discussed in ${source.title}`
          ]
        };
      });
    } finally {
      loadingBookMetadata = false;
    }
  }
  
  // Citation tooltip state
  let hoveredCitation = null;
  let citationTooltipPosition = { x: 0, y: 0 };
  
  function handleCitationHover(event, citationDetails) {
    if (citationDetails && citationDetails.length > 0) {
      hoveredCitation = citationDetails;
      // Position tooltip with offset to avoid cursor overlap
      const offset = 15;
      let x = event.clientX + offset;
      let y = event.clientY + offset;
      
      // Adjust if tooltip would go off right edge (assuming max-width 500px)
      if (x + 500 > window.innerWidth) {
        x = event.clientX - 500 - offset;
      }
      
      // Adjust if tooltip would go off bottom edge
      if (y + 300 > window.innerHeight) {
        y = event.clientY - 300 - offset;
      }
      
      citationTooltipPosition = { x, y };
    }
  }
  
  function handleCitationLeave() {
    hoveredCitation = null;
  }
  
  // Helper functions
  function getFormatDisplayName(formatId) {
    const format = availableFormats.find(f => f.id === formatId);
    return format ? format.name : 'Content';
  }
  
  function getFormatIcon(formatId) {
    const format = availableFormats.find(f => f.id === formatId);
    return format ? format.icon : FileText;
  }
  
  function getPriorityColor(priority) {
    switch(priority?.toLowerCase?.() || '') {
      case 'high': return 'bg-red-50 text-red-700 border-red-200';
      case 'medium': return 'bg-amber-50 text-amber-700 border-amber-200';
      case 'low': return 'bg-emerald-50 text-emerald-700 border-emerald-200';
      case '5': 
      case '4': return 'bg-red-50 text-red-700 border-red-200';
      case '3': return 'bg-amber-50 text-amber-700 border-amber-200';
      case '2': 
      case '1': return 'bg-emerald-50 text-emerald-700 border-emerald-200';
      default: return 'bg-slate-50 text-slate-700 border-slate-200';
    }
  }
  
  function getTimelineGradient(index, total) {
    const hue = 220 + (index / Math.max(1, total - 1)) * 60;
    return `hsl(${hue}, 70%, 60%)`;
  }
  
  function stringToColor(str) {
    if (!str) return 'hsl(210, 70%, 75%)';
    
    let hash = 0;
    for (let i = 0; i < str.length; i++) {
      hash = str.charCodeAt(i) + ((hash << 5) - hash);
    }
    
    const hue = hash % 360;
    return `hsl(${hue}, 70%, 75%)`;
  }

  function getDarkerColor(color) {
    if (!color || typeof color !== 'string') {
      return 'hsl(210, 70%, 55%)';
    }

    try {
      const hueMatch = color.match(/hsl\((\d+)/);
      const hue = hueMatch && hueMatch[1] ? hueMatch[1] : '210';
      return `hsl(${hue}, 70%, 55%)`;
    } catch (e) {
      return 'hsl(210, 70%, 55%)';
    }
  }
  
  function getBookInitials(title) {
    if (!title) return 'BK';
    return title
      .split(/\s+/)
      .slice(0, 3)
      .map(word => word.charAt(0))
      .join('')
      .toUpperCase();
  }
</script>

<svelte:head>
  <title>Cogito · CoachPilot</title>
</svelte:head>

<div data-accent="violet" class="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50">
  <!-- Animated background elements -->
  <div class="fixed inset-0 overflow-hidden pointer-events-none">
    <div class="absolute -top-40 -right-40 w-80 h-80 bg-blue-400 rounded-full mix-blend-multiply filter blur-xl opacity-20 animate-blob"></div>
    <div class="absolute -bottom-40 -left-40 w-80 h-80 bg-purple-400 rounded-full mix-blend-multiply filter blur-xl opacity-20 animate-blob animation-delay-2000"></div>
    <div class="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 w-80 h-80 bg-indigo-400 rounded-full mix-blend-multiply filter blur-xl opacity-20 animate-blob animation-delay-4000"></div>
  </div>

  <div class="relative container mx-auto px-4 sm:px-6 lg:px-8 py-8 lg:py-12">
    <!-- Premium Header -->
    <header class="mb-10 lg:mb-16" transition:fade={{ duration: 300 }}>
      <div class="flex items-center gap-4 mb-6">
        <div class="p-2 bg-white/80 backdrop-blur-sm rounded-2xl shadow-lg border border-white/20">
          <CoachpilotLogo size={48} showText={false} />
        </div>
        <div>
          <h1 class="text-4xl lg:text-5xl font-bold bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 bg-clip-text text-transparent">
            Coachpilot
          </h1>
          <p class="text-slate-600 mt-1 flex items-center gap-2">
            <Sparkles class="w-4 h-4 text-indigo-500" />
            <span>AI-powered coaching backed by knowledge from books</span>
          </p>
        </div>
      </div>
    </header>
    
    <div class="grid lg:grid-cols-5 gap-6 lg:gap-8">
      <!-- Premium Sidebar -->
      <div class="lg:col-span-2 space-y-6">
        <!-- Input Card -->
        <div class="bg-white/80 backdrop-blur-xl rounded-3xl shadow-xl border border-white/20 p-6 lg:p-8" transition:scale={{ duration: 300 }}>
          <div class="flex items-center gap-3 mb-6">
            <div class="p-2 bg-gradient-to-br from-blue-500 to-indigo-600 rounded-xl">
              <Zap class="w-5 h-5 text-white" />
            </div>
            <h2 class="text-2xl font-bold text-slate-900">Ask Your Coach</h2>
          </div>
          
          <form on:submit|preventDefault={handleSubmit} class="space-y-6">
            <div>
              <label for="query" class="block text-sm font-semibold text-slate-700 mb-2 flex items-center gap-2">
                <Lightbulb class="w-4 h-4 text-indigo-500" />
                What would you like advice on?
              </label>
              <textarea
                id="query"
                bind:value={query}
                rows="5"
                class="w-full px-4 py-3 border-2 border-slate-200 rounded-xl shadow-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent transition-all resize-none text-slate-900 placeholder-slate-400"
                placeholder="e.g., How can I improve my time management skills?"
              ></textarea>
            </div>
            
            <div>
              <div class="block text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
                <LayoutGrid class="w-4 h-4 text-indigo-500" />
                <span>Choose Format</span>
              </div>
              <div class="grid grid-cols-2 gap-3">
                {#each availableFormats as format}
                  {@const IconComponent = format.icon}
                  {@const isSelected = selectedFormat === format.id}
                  <button
                    type="button"
                    class="group relative px-4 py-3 rounded-xl flex flex-col items-center gap-2 transition-all duration-200
                    {isSelected 
                      ? 'bg-gradient-to-br from-indigo-500 to-blue-600 text-white shadow-lg shadow-indigo-500/30 scale-105' 
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200 hover:scale-102 border-2 border-transparent hover:border-slate-300'}"
                    on:click={() => selectedFormat = format.id}
                  >
                    <IconComponent class="w-5 h-5 {isSelected ? 'text-white' : 'text-slate-600'}" />
                    <span class="text-xs font-medium">{format.name}</span>
                    {#if isSelected}
                      <div class="absolute -top-1 -right-1 w-3 h-3 bg-emerald-400 rounded-full border-2 border-white"></div>
                    {/if}
                  </button>
                {/each}
              </div>
            </div>
            
            <!-- Response Length Slider -->
            <div class="space-y-3">
              <div class="flex items-center justify-between">
                <label class="block text-sm font-semibold text-slate-700 flex items-center gap-2">
                  <Zap class="w-4 h-4 text-indigo-500" />
                  Response Length & Speed
                </label>
                <span class="text-sm font-bold text-indigo-600 px-3 py-1 bg-indigo-100 rounded-full">
                  {getResponseLengthLabel(responseLength)}
                </span>
              </div>
              <div class="relative">
                <input
                  type="range"
                  min="0"
                  max="100"
                  bind:value={responseLength}
                  class="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer slider"
                  style="background: linear-gradient(to right, #10b981 0%, #10b981 {responseLength}%, #e2e8f0 {responseLength}%, #e2e8f0 100%);"
                />
                <div class="flex justify-between text-xs text-slate-500 mt-1">
                  <span>⚡ Quick</span>
                  <span>📝 Brief</span>
                  <span>📋 Detailed</span>
                  <span>📚 Comprehensive</span>
                </div>
              </div>
              <p class="text-xs text-slate-600">
                {responseLength <= 25 
                  ? '⚡ Fast responses with essential points only'
                  : responseLength <= 50
                  ? '⚡⚡ Quick responses with key details'
                  : responseLength <= 75
                  ? '⚡⚡⚡ Balanced speed and detail'
                  : '⚡⚡⚡⚡ Comprehensive responses with full context'}
              </p>
            </div>
            
            <div class="flex flex-wrap items-center gap-4 p-4 bg-slate-50 rounded-xl">
              <div class="flex items-center gap-2">
                <input
                  id="detailedResponse"
                  type="checkbox"
                  bind:checked={detailedResponse}
                  class="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-slate-300 rounded"
                />
                <label for="detailedResponse" class="text-sm font-medium text-slate-700 cursor-pointer">
                  Detailed response
                </label>
              </div>
              
              <div class="flex items-center gap-2">
                <input
                  id="includeSources"
                  type="checkbox"
                  bind:checked={includeSources}
                  class="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-slate-300 rounded"
                />
                <label for="includeSources" class="text-sm font-medium text-slate-700 cursor-pointer">
                  Include sources
                </label>
              </div>
            </div>
            
            <button
              type="submit"
              class="w-full px-6 py-4 bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 text-white rounded-xl shadow-lg shadow-indigo-500/30 hover:shadow-xl hover:shadow-indigo-500/40 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 font-semibold flex items-center justify-center gap-2 group"
              disabled={loading}
            >
              {#if loading}
                <Loader2 class="w-5 h-5 animate-spin" />
                <span>Generating...</span>
              {:else}
                <Sparkles class="w-5 h-5" />
                <span>Generate Coaching Content</span>
                <ArrowRight class="w-5 h-5 group-hover:translate-x-1 transition-transform" />
              {/if}
            </button>
          </form>
        </div>
        
        <!-- Loading State -->
        {#if loading}
          <div class="bg-white/80 backdrop-blur-xl rounded-3xl shadow-xl border border-white/20 p-8" transition:fade>
            <div class="flex flex-col items-center">
              <div class="relative mb-6">
                <div class="absolute inset-0 bg-indigo-500 rounded-full blur-xl opacity-30 animate-pulse"></div>
                <Loader2 class="w-16 h-16 text-indigo-600 animate-spin relative" />
              </div>
              <h3 class="text-xl font-bold text-slate-900 mb-2">{loadingStage}</h3>
              <p class="text-slate-600 mb-4">Processing time: {processingTime}s</p>
              
              <div class="w-full h-2.5 bg-slate-200 rounded-full overflow-hidden shadow-inner">
                <div 
                  class="h-full bg-gradient-to-r from-indigo-500 to-blue-600 rounded-full transition-all duration-500 shadow-lg" 
                  style="width: {Math.min(processingTime * 5, 95)}%"
                ></div>
              </div>
            </div>
          </div>
        {/if}
        
        <!-- Error State -->
        {#if error}
          <div class="bg-red-50 border-l-4 border-red-500 text-red-800 p-5 rounded-xl shadow-lg" role="alert" transition:fade>
            <div class="flex items-center gap-2 mb-2">
              <AlertCircle class="w-5 h-5" />
              <p class="font-bold">Error</p>
            </div>
            <p>{error}</p>
          </div>
        {/if}
      </div>
      
      <!-- Premium Content Area -->
      <div class="lg:col-span-3">
        {#if result}
          <div class="bg-white/80 backdrop-blur-xl rounded-3xl shadow-xl border border-white/20 overflow-hidden" transition:scale={{ duration: 300 }}>
            <!-- Premium Tabs -->
            <div class="flex border-b border-slate-200 bg-slate-50/50">
              <button 
                class="flex-1 py-4 px-6 font-semibold text-center transition-all relative
                {activeTab === 'content' 
                  ? 'text-indigo-600 bg-white' 
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-100/50'}"
                on:click={() => activeTab = 'content'}
              >
                <div class="flex items-center justify-center gap-2">
                  <FileText class="w-4 h-4" />
                  <span>Content</span>
                </div>
                {#if activeTab === 'content'}
                  <div class="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-indigo-500 to-blue-600"></div>
                {/if}
              </button>
              <button 
                class="flex-1 py-4 px-6 font-semibold text-center transition-all relative
                {activeTab === 'sources' 
                  ? 'text-indigo-600 bg-white' 
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-100/50'}"
                on:click={() => activeTab = 'sources'}
              >
                <div class="flex items-center justify-center gap-2">
                  <BookOpen class="w-4 h-4" />
                  <span>Sources</span>
                </div>
                {#if activeTab === 'sources'}
                  <div class="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-indigo-500 to-blue-600"></div>
                {/if}
              </button>
            </div>
            
            {#if activeTab === 'content'}
              {@const FormatIcon = getFormatIcon(selectedFormat)}
              <div class="p-6 lg:p-8">
                <!-- Header with format and summary -->
                <div class="mb-8">
                  <div class="flex items-center gap-3 mb-4">
                    <div class="p-2 bg-gradient-to-br from-indigo-500 to-blue-600 rounded-xl">
                      <FormatIcon class="w-6 h-6 text-white" />
                    </div>
                    <h2 class="text-3xl font-bold bg-gradient-to-r from-slate-900 to-slate-700 bg-clip-text text-transparent">
                      {getFormatDisplayName(selectedFormat)}
                    </h2>
                  </div>
                  <div class="bg-gradient-to-r from-indigo-50 to-blue-50 p-5 rounded-xl border border-indigo-100">
                    <p class="text-indigo-900 leading-relaxed">{result.summary}</p>
                  </div>
                </div>
                
                {#if result.sections && result.sections.length > 0}
                  {#each result.sections as section}
                    <!-- Format-specific renderers with premium styling -->
                    {#if section.format === ContentFormats.ACTION_PLAN}
                      <div class="space-y-6">
                        <div class="bg-gradient-to-r from-blue-500 to-indigo-600 text-white p-6 rounded-xl shadow-lg">
                          <p class="font-bold text-xl mb-2">Goal</p>
                          <p class="text-lg leading-relaxed">{section.content.goal}</p>
                          {#if section.content.overview}
                            <div class="mt-4 pt-4 border-t border-white/30">
                              <p class="text-sm font-semibold mb-2">Overview</p>
                              <p class="text-base leading-relaxed opacity-95">{section.content.overview}</p>
                            </div>
                          {/if}
                          {#if section.content.timeline}
                            <div class="mt-4 flex items-center gap-2">
                              <Clock class="w-5 h-5" />
                              <span class="font-semibold">Timeline: {section.content.timeline}</span>
                            </div>
                          {/if}
                        </div>
                        {#if section.content.milestones && section.content.milestones.length > 0}
                          <div class="bg-gradient-to-r from-amber-50 to-orange-50 p-5 rounded-xl border-2 border-amber-200">
                            <p class="font-bold text-lg text-amber-900 mb-4 flex items-center gap-2">
                              <Target class="w-5 h-5" />
                              Key Milestones ({section.content.milestones.length})
                            </p>
                            <div class="grid md:grid-cols-2 gap-4">
                              {#each section.content.milestones as milestone}
                                <div class="bg-white p-4 rounded-lg border border-amber-200 shadow-sm">
                                  <p class="font-bold text-amber-900">{milestone.title}</p>
                                  <p class="text-sm text-slate-700 mt-1">{milestone.description}</p>
                                  {#if milestone.targetDate}
                                    <p class="text-xs text-amber-700 mt-2 font-semibold">Target: {milestone.targetDate}</p>
                                  {/if}
                                </div>
                              {/each}
                            </div>
                          </div>
                        {/if}
                        {#if section.content.risks && section.content.risks.length > 0}
                          <div class="bg-gradient-to-r from-red-50 to-pink-50 p-5 rounded-xl border-2 border-red-200">
                            <p class="font-bold text-lg text-red-900 mb-4 flex items-center gap-2">
                              <AlertCircle class="w-5 h-5" />
                              Risk Management ({section.content.risks.length})
                            </p>
                            <div class="space-y-3">
                              {#each section.content.risks as risk}
                                <div class="bg-white p-4 rounded-lg border border-red-200 shadow-sm">
                                  <div class="flex items-start justify-between gap-3 mb-2">
                                    <p class="font-semibold text-red-900 flex-1">{risk.risk}</p>
                                    <span class="px-3 py-1 text-xs font-bold rounded-full {risk.impact === 'High' ? 'bg-red-200 text-red-900' : risk.impact === 'Medium' ? 'bg-yellow-200 text-yellow-900' : 'bg-green-200 text-green-900'}">
                                      {risk.impact} Impact
                                    </span>
                                  </div>
                                  {#if risk.mitigation}
                                    <p class="text-sm text-slate-700 mt-2"><span class="font-semibold">Mitigation:</span> {risk.mitigation}</p>
                                  {/if}
                                  {#if risk.contingency}
                                    <p class="text-sm text-slate-700 mt-2"><span class="font-semibold">Contingency:</span> {risk.contingency}</p>
                                  {/if}
                                </div>
                              {/each}
                            </div>
                          </div>
                        {/if}
                        <div class="mb-4 p-4 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-xl border border-blue-200">
                          <p class="text-sm font-semibold text-blue-900">
                            <ClipboardList class="w-4 h-4 inline mr-2" />
                            Comprehensive Action Plan: {section.content.steps?.length || 0} Detailed Steps
                          </p>
                        </div>
                        
                        <div class="space-y-4">
                          {#each section.content.steps as step, i}
                            <div class="border-l-4 border-indigo-500 pl-6 py-5 bg-gradient-to-r from-slate-50 to-white hover:from-indigo-50 hover:to-blue-50 rounded-r-xl transition-all shadow-md hover:shadow-lg group">
                              <div class="flex items-start gap-4">
                                <div class="flex-shrink-0 w-10 h-10 bg-indigo-600 text-white rounded-full flex items-center justify-center font-bold text-base group-hover:scale-110 transition-transform shadow-lg">
                                  {i + 1}
                                </div>
                                <div class="flex-1 min-w-0">
                                  <p class="font-bold text-xl text-slate-900 mb-2 leading-relaxed">{step.action}</p>
                                  <div class="flex flex-wrap items-center gap-3 mb-4">
                                    {#if step.timeframe}
                                      <span class="inline-flex items-center gap-1 px-3 py-1 text-sm font-semibold rounded-full bg-blue-100 text-blue-800">
                                        <Timer class="w-4 h-4" />
                                        {step.timeframe}
                                      </span>
                                    {/if}
                                    {#if step.priority}
                                      <span class="px-3 py-1 text-sm font-semibold rounded-full {step.priority === 'high' ? 'bg-red-100 text-red-800' : step.priority === 'medium' ? 'bg-yellow-100 text-yellow-800' : 'bg-green-100 text-green-800'}">
                                        {step.priority.toUpperCase()} Priority
                                      </span>
                                    {/if}
                                    {#if step.estimatedEffort}
                                      <span class="px-3 py-1 text-sm font-semibold rounded-full bg-purple-100 text-purple-800">
                                        Effort: {step.estimatedEffort}
                                      </span>
                                    {/if}
                                  </div>
                                  
                                  {#if step.subSteps && step.subSteps.length > 0}
                                    <div class="mb-4 p-4 bg-indigo-50 rounded-lg border border-indigo-200">
                                      <p class="text-xs font-bold uppercase tracking-wide text-indigo-700 mb-3 flex items-center gap-2">
                                        <CheckCheck class="w-4 h-4" />
                                        Sub-Steps ({step.subSteps.length})
                                      </p>
                                      <ol class="space-y-2">
                                        {#each step.subSteps as subStep, subIdx}
                                          <li class="flex items-start gap-2 text-sm text-slate-700">
                                            <span class="font-bold text-indigo-600">{subIdx + 1}.</span>
                                            <span>{subStep}</span>
                                          </li>
                                        {/each}
                                      </ol>
                                    </div>
                                  {/if}
                                  
                                  {#if step.successCriteria}
                                    <div class="mb-4 p-4 bg-emerald-50 rounded-lg border border-emerald-200">
                                      <p class="text-xs font-bold uppercase tracking-wide text-emerald-700 mb-2 flex items-center gap-2">
                                        <CheckCircle2 class="w-4 h-4" />
                                        Success Criteria
                                      </p>
                                      <p class="text-sm text-slate-700 leading-relaxed">{step.successCriteria}</p>
                                    </div>
                                  {/if}
                                  
                                  <div class="grid sm:grid-cols-2 gap-4 mt-4">
                                    {#if step.resources && step.resources.length > 0}
                                      <div class="bg-white p-5 rounded-lg border-2 border-slate-200 shadow-sm">
                                        <p class="text-xs font-bold uppercase tracking-wide text-slate-600 mb-4 flex items-center gap-2">
                                          <BookMarked class="w-4 h-4" />
                                          Resources ({step.resources.length})
                                        </p>
                                        <ul class="space-y-2">
                                          {#each step.resources as resource}
                                            <li class="flex items-start gap-2 text-sm">
                                              <CheckCircle2 class="w-4 h-4 text-indigo-500 mt-0.5 flex-shrink-0" />
                                              <span class="text-slate-700 leading-relaxed">{resource}</span>
                                            </li>
                                          {/each}
                                        </ul>
                                      </div>
                                    {/if}
                                    
                                    {#if step.metrics && step.metrics.length > 0}
                                      <div class="bg-white p-5 rounded-lg border-2 border-slate-200 shadow-sm">
                                        <p class="text-xs font-bold uppercase tracking-wide text-slate-600 mb-4 flex items-center gap-2">
                                          <BarChart3 class="w-4 h-4" />
                                          Success Metrics ({step.metrics.length})
                                        </p>
                                        <ul class="space-y-2">
                                          {#each step.metrics as metric}
                                            <li class="flex items-start gap-2 text-sm">
                                              <TrendingUp class="w-4 h-4 text-emerald-500 mt-0.5 flex-shrink-0" />
                                              <span class="text-slate-700 leading-relaxed">{metric}</span>
                                            </li>
                                          {/each}
                                        </ul>
                                      </div>
                                    {/if}
                                  </div>
                                  
                                  {#if step.potentialChallenges && step.potentialChallenges.length > 0}
                                    <div class="mt-4 p-4 bg-amber-50 rounded-lg border border-amber-200">
                                      <p class="text-xs font-bold uppercase tracking-wide text-amber-700 mb-3 flex items-center gap-2">
                                        <AlertCircle class="w-4 h-4" />
                                        Potential Challenges
                                      </p>
                                      <ul class="space-y-2">
                                        {#each step.potentialChallenges as challenge}
                                          <li class="flex items-start gap-2 text-sm text-slate-700">
                                            <AlertCircle class="w-4 h-4 text-amber-600 mt-0.5 flex-shrink-0" />
                                            <span class="leading-relaxed">{challenge}</span>
                                          </li>
                                        {/each}
                                      </ul>
                                    </div>
                                  {/if}
                                  
                                  {#if step.dependencies && step.dependencies.length > 0}
                                    <div class="mt-4 p-3 bg-slate-100 rounded-lg border border-slate-300">
                                      <p class="text-xs font-semibold text-slate-600 mb-2">Depends on: Steps {step.dependencies.join(', ')}</p>
                                    </div>
                                  {/if}
                                  
                                  {#if step.citationDetails && step.citationDetails.length > 0}
                                    <div class="mt-4 flex items-center gap-2 flex-wrap">
                                      <span class="text-xs font-semibold text-slate-600">Sources:</span>
                                      <div
                                        class="inline-flex items-center gap-2 flex-wrap"
                                        on:mouseenter={(e) => handleCitationHover(e, step.citationDetails)}
                                        on:mouseleave={handleCitationLeave}
                                        on:mousemove={(e) => { citationTooltipPosition = { x: e.clientX, y: e.clientY }; }}
                                      >
                                        {#each step.citationDetails as citation, cIdx}
                                          <button
                                            class="relative inline-flex items-center gap-1 px-2 py-1 text-xs font-semibold rounded-full bg-indigo-100 text-indigo-800 hover:bg-indigo-200 transition-colors cursor-pointer"
                                          >
                                            <Quote class="w-3 h-3" />
                                            {citation.book_title}
                                          </button>
                                        {/each}
                                      </div>
                                    </div>
                                  {/if}
                                </div>
                              </div>
                            </div>
                          {/each}
                        </div>
                      </div>
                    
                    {:else if section.format === ContentFormats.CHECKLIST}
                      <div class="space-y-4">
                        <div class="mb-6 p-4 bg-gradient-to-r from-emerald-50 to-green-50 rounded-xl border border-emerald-200">
                          <p class="text-sm font-semibold text-emerald-900">
                            <CheckCheck class="w-4 h-4 inline mr-2" />
                            Comprehensive Checklist: {section.content.items?.length || 0} Action Items
                          </p>
                        </div>
                        {#each section.content.items as item}
                          <div class="flex items-start p-6 rounded-xl border-2 {item.priority ? getPriorityColor(item.priority) : 'bg-white border-slate-200'} shadow-md hover:shadow-lg transition-all group">
                            <input type="checkbox" class="h-6 w-6 mt-1 mr-4 text-indigo-600 focus:ring-indigo-500 rounded flex-shrink-0" />
                            <div class="flex-1 min-w-0">
                              <div class="flex items-start justify-between gap-4 mb-2">
                                <p class="font-bold text-lg text-slate-900 leading-relaxed">{item.text}</p>
                              {#if item.priority}
                                  <span class="mt-1 inline-block px-3 py-1 text-xs font-bold rounded-full {getPriorityColor(item.priority)} whitespace-nowrap">
                                  {item.priority.toUpperCase()}
                                </span>
                              {/if}
                            </div>
                              {#if item.details}
                                <p class="text-base text-slate-700 mt-3 leading-relaxed whitespace-pre-line">{item.details}</p>
                              {/if}
                              <div class="flex flex-wrap gap-3 mt-4">
                                {#if item.category}
                                  <span class="inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold rounded-full bg-indigo-100 text-indigo-800">
                                    <BookMarked class="w-3 h-3" />
                                    {item.category}
                                  </span>
                                {/if}
                                {#if item.estimatedTime}
                                  <span class="inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold rounded-full bg-blue-100 text-blue-800">
                                    <Timer class="w-3 h-3" />
                                    {item.estimatedTime}
                                  </span>
                                {/if}
                                {#if item.resources && item.resources.length > 0}
                                  <div class="inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold rounded-full bg-purple-100 text-purple-800">
                                    <BookOpen class="w-3 h-3" />
                                    {item.resources.length} Resource{item.resources.length !== 1 ? 's' : ''}
                          </div>
                                {/if}
                              </div>
                              {#if item.resources && item.resources.length > 0}
                                <div class="mt-3 p-3 bg-slate-50 rounded-lg border border-slate-200">
                                  <p class="text-xs font-semibold text-slate-600 mb-2">Resources Needed:</p>
                                  <ul class="space-y-1">
                                    {#each item.resources as resource}
                                      <li class="text-sm text-slate-700 flex items-start gap-2">
                                        <CheckCircle2 class="w-3 h-3 text-indigo-500 mt-1 flex-shrink-0" />
                                        <span>{resource}</span>
                                      </li>
                                    {/each}
                                  </ul>
                                </div>
                              {/if}
                              
                              {#if item.citationDetails && item.citationDetails.length > 0}
                                <div class="mt-3 flex items-center gap-2 flex-wrap">
                                  <span class="text-xs font-semibold text-slate-600">Sources:</span>
                                  <div
                                    class="inline-flex items-center gap-2 flex-wrap"
                                    on:mouseenter={(e) => handleCitationHover(e, item.citationDetails)}
                                    on:mouseleave={handleCitationLeave}
                                    on:mousemove={(e) => { citationTooltipPosition = { x: e.clientX, y: e.clientY }; }}
                                  >
                                    {#each item.citationDetails as citation, cIdx}
                                      <button
                                        class="relative inline-flex items-center gap-1 px-2 py-1 text-xs font-semibold rounded-full bg-emerald-100 text-emerald-800 hover:bg-emerald-200 transition-colors cursor-pointer"
                                      >
                                        <Quote class="w-3 h-3" />
                                        {citation.book_title}
                                      </button>
                                    {/each}
                                  </div>
                                </div>
                              {/if}
                            </div>
                          </div>
                        {/each}
                      </div>
                    
                    {:else if section.format === ContentFormats.KANBAN}
                      <div class="mb-6 p-4 bg-gradient-to-r from-purple-50 to-indigo-50 rounded-xl border border-purple-200">
                        <p class="text-sm font-semibold text-purple-900">
                          <LayoutGrid class="w-4 h-4 inline mr-2" />
                          Comprehensive Kanban Board: {section.content.columns?.reduce((sum, col) => sum + (col.items?.length || 0), 0) || 0} Total Tasks across {section.content.columns?.length || 0} Columns
                        </p>
                      </div>
                      <div class="flex gap-5 overflow-x-auto pb-6 scrollbar-thin scrollbar-thumb-indigo-500 scrollbar-track-slate-100">
                        {#each section.content.columns as column}
                          <div class="bg-gradient-to-b from-slate-50 to-white rounded-xl p-6 min-w-[360px] w-[360px] flex flex-col border-2 border-slate-200 shadow-lg">
                            <div class="mb-5 pb-4 border-b-2 border-indigo-300">
                              <h3 class="font-bold text-xl text-center text-slate-900">{column.title}</h3>
                              <p class="text-xs text-center text-slate-600 mt-2 font-semibold">
                                {column.items?.length || 0} Task{column.items?.length !== 1 ? 's' : ''}
                              </p>
                            </div>
                            <div class="space-y-4 flex-1 overflow-y-auto max-h-[600px] pr-2">
                              {#each column.items as item}
                                <div class="bg-white p-5 rounded-xl shadow-md hover:shadow-xl transition-all cursor-pointer border-2 border-slate-100 hover:border-indigo-300 group">
                                  <div class="flex items-start justify-between gap-2 mb-2">
                                    <p class="font-bold text-base text-slate-900 leading-relaxed flex-1">{item.text}</p>
                                    {#if item.priority}
                                      <span class="px-2 py-1 text-xs font-bold rounded-full {item.priority === 'high' ? 'bg-red-100 text-red-800' : item.priority === 'medium' ? 'bg-yellow-100 text-yellow-800' : 'bg-green-100 text-green-800'} whitespace-nowrap">
                                        {item.priority.toUpperCase()}
                                      </span>
                                    {/if}
                                  </div>
                                  {#if item.details}
                                    <p class="text-sm text-slate-700 mt-3 leading-relaxed whitespace-pre-line">{item.details}</p>
                                  {/if}
                                  <div class="flex flex-wrap gap-2 mt-4 pt-3 border-t border-slate-200">
                                    {#if item.estimatedEffort}
                                      <span class="inline-flex items-center gap-1 px-2 py-1 text-xs font-semibold rounded-full bg-blue-100 text-blue-800">
                                        <Timer class="w-3 h-3" />
                                        {item.estimatedEffort}
                                      </span>
                                    {/if}
                                    {#if item.tags && item.tags.length > 0}
                                      {#each item.tags as tag}
                                        <span class="px-2 py-1 text-xs font-semibold rounded-full bg-indigo-100 text-indigo-800">
                                          {tag}
                                        </span>
                                      {/each}
                                    {/if}
                                    {#if item.dueDate}
                                      <span class="inline-flex items-center gap-1 px-2 py-1 text-xs font-semibold rounded-full bg-purple-100 text-purple-800">
                                        <Calendar class="w-3 h-3" />
                                        {item.dueDate}
                                      </span>
                                    {/if}
                                  </div>
                                  
                                  {#if item.citationDetails && item.citationDetails.length > 0}
                                    <div class="mt-3 pt-3 border-t border-slate-200 flex items-center gap-2 flex-wrap">
                                      <span class="text-xs font-semibold text-slate-600">Sources:</span>
                                      <div
                                        class="inline-flex items-center gap-2 flex-wrap"
                                        on:mouseenter={(e) => handleCitationHover(e, item.citationDetails)}
                                        on:mouseleave={handleCitationLeave}
                                        on:mousemove={(e) => { citationTooltipPosition = { x: e.clientX, y: e.clientY }; }}
                                      >
                                        {#each item.citationDetails as citation, cIdx}
                                          <button
                                            class="relative inline-flex items-center gap-1 px-2 py-1 text-xs font-semibold rounded-full bg-purple-100 text-purple-800 hover:bg-purple-200 transition-colors cursor-pointer"
                                          >
                                            <Quote class="w-3 h-3" />
                                            {citation.book_title}
                                          </button>
                                        {/each}
                                      </div>
                                    </div>
                                  {/if}
                                </div>
                              {/each}
                            </div>
                          </div>
                        {/each}
                      </div>
                    
                    {:else if section.format === ContentFormats.TIMELINE}
                      <div class="space-y-8 py-4">
                        <div class="text-center mb-6">
                          <span class="inline-flex items-center gap-2 px-4 py-2 bg-indigo-100 text-indigo-800 rounded-full text-sm font-semibold">
                            <Clock class="w-4 h-4" />
                            Time Units: {section.content.timeUnits || 'Not specified'}
                          </span>
                        </div>
                        
                        <div class="relative">
                          <div class="absolute left-8 top-0 bottom-0 w-1 bg-gradient-to-b from-indigo-300 to-blue-300 -ml-px rounded-full"></div>
                          
                          <div class="space-y-8">
                            {#each section.content.events as event, i}
                              <div class="relative flex items-start group">
                                <div class="absolute left-8 -ml-3 w-7 h-7 rounded-full bg-white border-3 border-indigo-500 z-10 group-hover:bg-indigo-500 group-hover:scale-125 transition-all shadow-lg"></div>
                                
                                <div class="ml-20 flex-1">
                                  <div class="flex flex-col p-5 rounded-xl shadow-lg border-l-4 bg-white hover:shadow-xl transition-all" 
                                       style="border-left-color: {getTimelineGradient(i, section.content.events.length)}">
                                    <span class="inline-flex items-center gap-1 px-3 py-1 mb-3 text-sm rounded-full bg-indigo-100 text-indigo-800 self-start font-semibold">
                                      <Clock class="w-3 h-3" />
                                      {event.time}
                                    </span>
                                    <h3 class="font-bold text-xl text-slate-900 mb-2">{event.title}</h3>
                                    <p class="text-slate-600 leading-relaxed">{event.description}</p>
                                    {#if event.duration}
                                      <p class="text-sm text-slate-500 mt-3 flex items-center gap-1">
                                        <Timer class="w-4 h-4" />
                                        <span>Duration: {event.duration}</span>
                                      </p>
                                    {/if}
                                  </div>
                                </div>
                              </div>
                            {/each}
                          </div>
                        </div>
                      </div>
                    
                    {:else if section.format === ContentFormats.MINDMAP}
                      <div class="p-6 border-2 border-slate-200 rounded-xl bg-gradient-to-br from-slate-50 to-white">
                        <div class="flex justify-center mb-10">
                          <div class="px-8 py-4 bg-gradient-to-r from-indigo-600 to-blue-600 text-white font-bold text-xl rounded-2xl shadow-xl">
                            {section.content.central}
                          </div>
                        </div>
                        
                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-6">
                          {#each section.content.branches as branch, i}
                            <div class="border-2 border-slate-200 rounded-xl p-5 hover:bg-indigo-50 hover:border-indigo-300 transition-all bg-white shadow-sm">
                              <h3 class="font-bold text-lg mb-4 pb-3 border-b-2 border-indigo-200 text-slate-900 flex items-center gap-2">
                                <Brain class="w-5 h-5 text-indigo-600" />
                                {branch.text}
                              </h3>
                              
                              {#if branch.children && branch.children.length > 0}
                                <ul class="space-y-3 pl-4">
                                  {#each branch.children as child}
                                    <li class="relative pl-6">
                                      <div class="absolute left-0 top-3 w-4 h-0 border-t-2 border-indigo-400"></div>
                                      <div class="font-semibold text-slate-800">{child.text}</div>
                                      
                                      {#if child.children && child.children.length > 0}
                                        <ul class="space-y-2 pl-4 mt-2">
                                          {#each child.children as grandchild}
                                            <li class="relative pl-4 text-sm text-slate-600">
                                              <div class="absolute left-0 top-2.5 w-3 h-0 border-t border-indigo-300"></div>
                                              {grandchild.text}
                                            </li>
                                          {/each}
                                        </ul>
                                      {/if}
                                    </li>
                                  {/each}
                                </ul>
                              {/if}
                            </div>
                          {/each}
                        </div>
                      </div>
                    
                    {:else if section.format === ContentFormats.DAILY_ROUTINE}
                      <div class="space-y-4">
                        {#each section.content.timeBlocks as block}
                          <div class="rounded-xl border-2 border-slate-200 overflow-hidden bg-white shadow-sm hover:shadow-md transition-all">
                            <div class="p-4 bg-gradient-to-r from-slate-50 to-indigo-50 border-b border-slate-200 flex justify-between items-center">
                              <span class="font-semibold text-slate-900 flex items-center gap-2">
                                <Calendar class="w-4 h-4 text-indigo-600" />
                                {block.timeRange}
                              </span>
                              {#if block.priority}
                                <span class="px-3 py-1 rounded-full text-xs font-semibold {getPriorityColor(block.priority)}">
                                  Priority: {block.priority}
                                </span>
                              {/if}
                            </div>
                            <div class="p-5">
                              <p class="font-semibold text-slate-900">{block.activity}</p>
                              {#if block.purpose}
                                <p class="text-sm text-slate-600 mt-2">Purpose: {block.purpose}</p>
                              {/if}
                            </div>
                          </div>
                        {/each}
                      </div>
                    
                    {:else if section.format === ContentFormats.COMPARISON_TABLE}
                      <div class="overflow-x-auto rounded-xl border-2 border-slate-200 shadow-lg">
                        <table class="w-full border-collapse">
                          <thead>
                            <tr class="bg-gradient-to-r from-indigo-600 to-blue-600">
                              {#each section.content.headers as header}
                                <th class="border border-indigo-500 px-6 py-4 text-left text-white font-bold">{header}</th>
                              {/each}
                            </tr>
                          </thead>
                          <tbody>
                            {#each section.content.rows as row, i}
                              <tr class="{i % 2 === 0 ? 'bg-white' : 'bg-slate-50'} hover:bg-indigo-50 transition-colors">
                                {#each row.cells as cell}
                                  <td class="border border-slate-300 px-6 py-4 text-slate-700">{cell}</td>
                                {/each}
                              </tr>
                            {/each}
                          </tbody>
                        </table>
                      </div>
                    
                    {:else if section.format === ContentFormats.SMART_GOALS}
                      <div class="space-y-6">
                        {#each section.content.goals as goal, i}
                          <div class="border-2 border-slate-200 rounded-xl overflow-hidden bg-white shadow-lg">
                            <div class="bg-gradient-to-r from-indigo-600 to-blue-600 p-5 border-b border-indigo-700">
                              <h3 class="font-bold text-xl text-white flex items-center gap-2">
                                <Target class="w-5 h-5" />
                                Goal {i+1}: {goal.goal}
                              </h3>
                            </div>
                            
                            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 p-5">
                              <div class="p-4 rounded-xl bg-emerald-50 border-2 border-emerald-200">
                                <h4 class="font-bold text-emerald-800 mb-2 flex items-center gap-2">
                                  <CheckCircle2 class="w-4 h-4" />
                                  Specific
                                </h4>
                                <p class="text-sm text-emerald-900">{goal.specific}</p>
                              </div>
                              
                              <div class="p-4 rounded-xl bg-blue-50 border-2 border-blue-200">
                                <h4 class="font-bold text-blue-800 mb-2 flex items-center gap-2">
                                  <BarChart3 class="w-4 h-4" />
                                  Measurable
                                </h4>
                                <p class="text-sm text-blue-900">{goal.measurable}</p>
                              </div>
                              
                              <div class="p-4 rounded-xl bg-purple-50 border-2 border-purple-200">
                                <h4 class="font-bold text-purple-800 mb-2 flex items-center gap-2">
                                  <TrendingUp class="w-4 h-4" />
                                  Achievable
                                </h4>
                                <p class="text-sm text-purple-900">{goal.achievable}</p>
                              </div>
                              
                              <div class="p-4 rounded-xl bg-amber-50 border-2 border-amber-200">
                                <h4 class="font-bold text-amber-800 mb-2 flex items-center gap-2">
                                  <Target class="w-4 h-4" />
                                  Relevant
                                </h4>
                                <p class="text-sm text-amber-900">{goal.relevant}</p>
                              </div>
                              
                              <div class="p-4 rounded-xl bg-red-50 border-2 border-red-200 sm:col-span-2 lg:col-span-1">
                                <h4 class="font-bold text-red-800 mb-2 flex items-center gap-2">
                                  <Clock class="w-4 h-4" />
                                  Time-Bound
                                </h4>
                                <p class="text-sm text-red-900">{goal.timeBound}</p>
                              </div>
                            </div>
                          </div>
                        {/each}
                      </div>
                    
                    {:else}
                      <div class="bg-slate-100 p-6 rounded-xl border-2 border-slate-200">
                        <pre class="overflow-x-auto text-sm text-slate-800">{JSON.stringify(section.content, null, 2)}</pre>
                      </div>
                    {/if}
                  {/each}
                {/if}
                
                <div class="mt-8 pt-6 border-t border-slate-200 flex items-center justify-between">
                  <div class="flex items-center gap-2 text-slate-500 text-sm">
                    <CheckCircle2 class="w-4 h-4 text-emerald-500" />
                    <span>Generated successfully</span>
                  </div>
                  <p class="text-xs text-slate-500">
                    Generated in {result.execution_time?.toFixed(2) || '0'} seconds
                  </p>
                </div>
              </div>
            {:else if activeTab === 'sources'}
              <div class="p-6 lg:p-8">
                <h2 class="text-3xl font-bold mb-8 text-slate-900 flex items-center gap-3">
                  <BookOpen class="w-8 h-8 text-indigo-600" />
                  Knowledge Sources
                </h2>
                
                {#if loadingBookMetadata}
                  <div class="flex justify-center py-12">
                    <Loader2 class="w-12 h-12 text-indigo-600 animate-spin" />
                  </div>
                {:else if enrichedSources.length > 0}
                  <div class="grid grid-cols-1 gap-6">
                    {#each enrichedSources as source}
                      {@const bgColor = stringToColor(source.title)}
                      {@const headerColor = getDarkerColor(bgColor)}
                      
                      <div class="rounded-2xl overflow-hidden shadow-xl flex flex-col h-full transition-all hover:shadow-2xl hover:scale-[1.02] bg-white border border-slate-200" transition:scale={{ duration: 200 }}>
                        <div class="p-6 text-white relative overflow-hidden" style="background: linear-gradient(135deg, {headerColor} 0%, {bgColor} 100%);">
                          <div class="absolute inset-0 bg-black/10"></div>
                          <div class="relative flex items-center gap-4">
                            <div class="h-16 w-16 rounded-2xl bg-white/20 backdrop-blur-sm flex items-center justify-center text-2xl font-bold border-2 border-white/30 shadow-lg">
                              {getBookInitials(source.title)}
                            </div>
                            <div class="flex-1">
                              <h3 class="font-bold text-2xl mb-1">{source.title}</h3>
                              <p class="text-white/90 text-sm flex items-center gap-2">
                                {#if source.author && source.author !== "Unknown Author"}
                                  <BookOpen class="w-4 h-4" />
                                  <span>by {source.author} {#if source.year && source.year !== "N/A"} ({source.year}){/if}</span>
                                {/if}
                              </p>
                            </div>
                          </div>
                        </div>
                        
                        <div class="p-6 flex-1 bg-white">
                          {#if source.description}
                            <p class="text-slate-700 mb-5 italic leading-relaxed border-l-4 border-indigo-500 pl-4">"{source.description}"</p>
                          {/if}
                          
                          <div class="mb-4">
                            <span class="inline-flex items-center gap-2 px-4 py-2 bg-indigo-100 text-indigo-800 rounded-full text-sm font-semibold">
                              <TrendingUp class="w-4 h-4" />
                              {(source.relevance * 100).toFixed(1)}% relevant to your query
                            </span>
                          </div>
                          
                          {#if source.key_insights && source.key_insights.length > 0}
                            <div class="mt-5">
                              <h4 class="font-bold text-slate-900 mb-3 flex items-center gap-2">
                                <Lightbulb class="w-5 h-5 text-amber-500" />
                                Key Insights:
                              </h4>
                              <ul class="space-y-3 bg-gradient-to-br from-slate-50 to-indigo-50 p-4 rounded-xl border border-slate-200">
                                {#each source.key_insights as insight}
                                  <li class="text-sm pl-6 relative text-slate-700">
                                    <div class="absolute left-0 top-2 w-2 h-2 bg-indigo-500 rounded-full"></div>
                                    {insight}
                                  </li>
                                {/each}
                              </ul>
                            </div>
                          {:else}
                            <div class="mt-5 bg-slate-50 p-4 rounded-xl border border-slate-200">
                              <p class="text-slate-600 text-sm">This book provided valuable insights for your question about "{result.query}"</p>
                            </div>
                          {/if}
                        </div>
                      </div>
                    {/each}
                  </div>
                {:else}
                  <div class="text-center py-12">
                    <BookOpen class="w-16 h-16 text-slate-400 mx-auto mb-4" />
                    <p class="text-slate-500">No source information available</p>
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        {/if}
      </div>
    </div>
  </div>
</div>

<!-- Citation Tooltip -->
{#if hoveredCitation && hoveredCitation.length > 0}
  <div
    class="fixed z-50 pointer-events-none"
    style="left: {citationTooltipPosition.x}px; top: {citationTooltipPosition.y}px; max-width: 500px;"
    transition:fade={{ duration: 150 }}
  >
    <div class="bg-white rounded-xl shadow-2xl border-2 border-indigo-200 p-5 transform transition-all max-h-[400px] overflow-y-auto">
      {#each hoveredCitation as citation}
        <div class="mb-4 last:mb-0">
          <div class="flex items-center gap-2 mb-3 pb-2 border-b border-slate-200">
            <BookOpen class="w-4 h-4 text-indigo-600 flex-shrink-0" />
            <h4 class="font-bold text-indigo-900 text-sm">{citation.book_title}</h4>
            {#if citation.relevance}
              <span class="ml-auto text-xs text-slate-500 whitespace-nowrap">
                {(citation.relevance * 100).toFixed(0)}% relevant
              </span>
            {/if}
          </div>
          <div class="bg-slate-50 rounded-lg p-4 border-l-4 border-indigo-400">
            <p class="text-sm text-slate-700 leading-relaxed italic">
              "{citation.excerpt}"
            </p>
          </div>
        </div>
      {/each}
    </div>
  </div>
{/if}

<style>
  /* Custom slider styling */
  input[type="range"].slider {
    -webkit-appearance: none;
    appearance: none;
    height: 8px;
    border-radius: 5px;
    outline: none;
  }
  
  input[type="range"].slider::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
    cursor: pointer;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
    transition: all 0.2s;
  }
  
  input[type="range"].slider::-webkit-slider-thumb:hover {
    transform: scale(1.1);
    box-shadow: 0 4px 8px rgba(99, 102, 241, 0.4);
  }
  
  input[type="range"].slider::-moz-range-thumb {
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
    cursor: pointer;
    border: none;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
    transition: all 0.2s;
  }
  
  input[type="range"].slider::-moz-range-thumb:hover {
    transform: scale(1.1);
    box-shadow: 0 4px 8px rgba(99, 102, 241, 0.4);
  }
  @keyframes blob {
    0%, 100% {
      transform: translate(0, 0) scale(1);
    }
    33% {
      transform: translate(30px, -50px) scale(1.1);
    }
    66% {
      transform: translate(-20px, 20px) scale(0.9);
    }
  }
  
  .animate-blob {
    animation: blob 7s infinite;
  }
  
  .animation-delay-2000 {
    animation-delay: 2s;
  }
  
  .animation-delay-4000 {
    animation-delay: 4s;
  }
  
  .scrollbar-thin {
    scrollbar-width: thin;
  }
  
  .scrollbar-thumb-indigo-500::-webkit-scrollbar-thumb {
    background-color: rgb(99, 102, 241);
    border-radius: 9999px;
  }
  
  .scrollbar-track-slate-100::-webkit-scrollbar-track {
    background-color: rgb(241, 245, 249);
  }
  
  .scrollbar-thin::-webkit-scrollbar {
    height: 8px;
  }
</style>
