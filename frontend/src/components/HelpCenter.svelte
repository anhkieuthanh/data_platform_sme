<script lang="ts">
  import { onMount } from 'svelte';
  import { guides, type GuideArticle } from '../lib/guides';
  import { trackEvent } from '../lib/telemetry';

  // Allow tab redirection to pre-select an article
  export let selectedArticleId: string = '';

  let searchQuery = '';
  let activeArticle: GuideArticle | null = null;
  let activeCategory: string = 'Tất cả';

  // Extract categories dynamically
  const categories = ['Tất cả', ...Array.from(new Set(guides.map(g => g.category)))];

  $: filteredGuides = guides.filter(g => {
    const matchesSearch = g.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          g.summary.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCategory = activeCategory === 'Tất cả' || g.category === activeCategory;
    return matchesSearch && matchesCategory;
  });

  // Watch selectedArticleId prop for updates
  $: if (selectedArticleId) {
    const article = guides.find(g => g.id === selectedArticleId);
    if (article) {
      activeArticle = article;
      activeCategory = 'Tất cả';
    }
  }

  onMount(() => {
    trackEvent('help_center_loaded');
    if (selectedArticleId) {
      const article = guides.find(g => g.id === selectedArticleId);
      if (article) {
        activeArticle = article;
      }
    } else {
      activeArticle = guides[0];
    }
  });

  function selectArticle(article: GuideArticle) {
    activeArticle = article;
    selectedArticleId = article.id;
    trackEvent('help_article_viewed', { article_id: article.id, title: article.title });
  }

  function handleCategoryClick(cat: string) {
    activeCategory = cat;
    if (filteredGuides.length > 0) {
      activeArticle = filteredGuides[0];
    } else {
      activeArticle = null;
    }
  }
</script>

<div class="grid grid-cols-1 lg:grid-cols-4 gap-8 min-h-[calc(100vh-12rem)]">
  <!-- Left Sidebar (Search, Categories & Guides List) -->
  <div class="lg:col-span-1 space-y-6 bg-[#0f111a]/80 border border-slate-800 rounded-xl p-5 backdrop-blur-md flex flex-col h-[calc(100vh-12rem)] sticky top-24">
    <!-- Search Input -->
    <div class="relative">
      <input
        type="text"
        bind:value={searchQuery}
        placeholder="Tìm kiếm hướng dẫn..."
        class="w-full bg-slate-950 border border-slate-800 rounded-lg pl-10 pr-4 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-violet-500 transition-colors"
      />
      <svg class="w-4 h-4 text-slate-500 absolute left-3.5 top-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
      </svg>
    </div>

    <!-- Categories List -->
    <div class="flex flex-wrap gap-1.5 pb-2 border-b border-slate-800">
      {#each categories as cat}
        <button
          on:click={() => handleCategoryClick(cat)}
          class="px-2.5 py-1 rounded text-xs font-semibold transition-all cursor-pointer
          {activeCategory === cat 
            ? 'bg-violet-600/20 text-violet-400 border border-violet-500/30' 
            : 'bg-slate-900/50 text-slate-400 hover:text-slate-200 border border-transparent'}"
        >
          {cat}
        </button>
      {/each}
    </div>

    <!-- Guides List Scrollable -->
    <div class="flex-grow overflow-y-auto space-y-2 pr-1 custom-scrollbar">
      {#if filteredGuides.length === 0}
        <p class="text-xs text-slate-500 text-center py-8">Không tìm thấy hướng dẫn nào.</p>
      {:else}
        {#each filteredGuides as guide}
          <button
            on:click={() => selectArticle(guide)}
            class="w-full text-left p-3 rounded-lg border transition-all cursor-pointer flex flex-col space-y-1 group
            {activeArticle && activeArticle.id === guide.id 
              ? 'bg-gradient-to-r from-violet-600/10 to-indigo-600/5 border-violet-500/30 text-violet-400' 
              : 'bg-slate-950/40 hover:bg-slate-900/30 border-slate-900 text-slate-400 hover:text-slate-200'}"
          >
            <span class="text-xs font-bold uppercase tracking-wider text-violet-500">{guide.category}</span>
            <span class="text-sm font-semibold truncate group-hover:text-slate-100 transition-colors">{guide.title}</span>
            <span class="text-[11px] text-slate-500 line-clamp-2 leading-relaxed">{guide.summary}</span>
          </button>
        {/each}
      {/if}
    </div>
  </div>

  <!-- Right Panel (Article Details View) -->
  <div class="lg:col-span-3 bg-[#0f111a]/80 border border-slate-800 rounded-xl p-8 backdrop-blur-md flex flex-col h-[calc(100vh-12rem)] overflow-y-auto">
    {#if activeArticle}
      <article class="space-y-6 max-w-3xl">
        <!-- Header -->
        <div class="border-b border-slate-800 pb-5 space-y-2">
          <div class="inline-flex items-center px-2.5 py-0.5 rounded text-xs font-bold uppercase tracking-wide bg-violet-500/10 text-violet-400 border border-violet-500/20">
            {activeArticle.category}
          </div>
          <h2 class="text-2xl lg:text-3xl font-extrabold text-slate-100">{activeArticle.title}</h2>
          <p class="text-sm text-slate-400 leading-relaxed italic">{activeArticle.summary}</p>
        </div>

        <!-- Body Content -->
        <div class="prose prose-invert max-w-none text-slate-300 space-y-5 text-sm leading-relaxed 
          [&_h3]:text-base [&_h3]:font-bold [&_h3]:text-slate-100 [&_h3]:mt-6 [&_h3]:mb-2
          [&_ol]:list-decimal [&_ol]:pl-5 [&_ol]:space-y-3
          [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-2
          [&_code]:bg-slate-950 [&_code]:text-violet-400 [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:rounded [&_code]:font-mono [&_code]:text-xs
          [&_pre]:bg-slate-950 [&_pre]:border [&_pre]:border-slate-800 [&_pre]:p-4 [&_pre]:rounded-lg [&_pre]:font-mono [&_pre]:text-xs [&_pre]:overflow-x-auto [&_pre]:text-slate-300 [&_pre]:leading-relaxed"
        >
          {@html activeArticle.content}
        </div>
      </article>
    {:else}
      <div class="flex-grow flex flex-col items-center justify-center text-slate-500 space-y-3 py-16">
        <svg class="w-12 h-12 text-slate-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
        </svg>
        <span class="text-sm">Vui lòng chọn hoặc tìm kiếm bài hướng dẫn khắc phục sự cố.</span>
      </div>
    {/if}
  </div>
</div>

<style>
  /* Custom scrollbar utility */
  .custom-scrollbar::-webkit-scrollbar {
    width: 4px;
  }
  .custom-scrollbar::-webkit-scrollbar-track {
    background: transparent;
  }
  .custom-scrollbar::-webkit-scrollbar-thumb {
    background: #1e293b;
    border-radius: 4px;
  }
  .custom-scrollbar::-webkit-scrollbar-thumb:hover {
    background: #334155;
  }
</style>
