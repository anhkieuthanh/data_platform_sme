<script lang="ts">
  import { onMount } from 'svelte';
  import { activeTenant } from '../stores/tenant';
  import { authenticatedFetch } from '../lib/auth';

  let currentDashboard = 'ecom_sales';
  
  const dashboards = [
    { id: 'ecom_sales', name: 'E-Commerce Overview' },
    { id: 'user_insights', name: 'User Growth & Metrics' },
  ];

  let refreshing = false;

  function refreshDashboard() {
    refreshing = true;
    setTimeout(() => {
      refreshing = false;
      if (mode === 'live') {
        fetchEmbedUrl();
      }
    }, 1200);
  }

  // Sprint 3 Live Metabase Embedding State
  let mode: 'demo' | 'live' = 'demo';
  let embedUrl = '';
  let loadingEmbed = false;
  let connectionError = '';

  async function fetchEmbedUrl() {
    loadingEmbed = true;
    connectionError = '';
    try {
      const res = await authenticatedFetch(`http://localhost:8000/api/analytics/embed-url`, {
        headers: { 'X-Tenant-ID': $activeTenant.id }
      });
      if (res.ok) {
        const data = await res.json();
        if (data.status === 'no_connection') {
          connectionError = data.message;
          embedUrl = '';
        } else {
          embedUrl = data.embed_url;
        }
      } else {
        const errData = await res.json().catch(() => ({}));
        connectionError = errData.detail || 'Could not fetch signed token from control plane API. Make sure backend and Metabase containers are fully healthy and running.';
        embedUrl = '';
      }
    } catch (e) {
      console.error('Failed to fetch Metabase embed URL', e);
      connectionError = 'Error connecting to control plane API.';
    } finally {
      loadingEmbed = false;
    }
  }

  function toggleMode(newMode: 'demo' | 'live') {
    mode = newMode;
    if (mode === 'live' && !embedUrl) {
      fetchEmbedUrl();
    }
  }

  // Refetch embed URL if activeTenant changes in live mode
  $: if ($activeTenant && mode === 'live') {
    fetchEmbedUrl();
  }
</script>

<div class="space-y-8 max-w-6xl mx-auto p-4 animate-fade-in">
  <!-- Title section -->
  <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
    <div>
      <h2 class="text-2xl font-bold text-slate-100">Analytics Workspace</h2>
      <p class="text-sm text-slate-400">View your processed data directly through embedded Metabase dashboard templates.</p>
    </div>
    
    <!-- Mode switch & control bar -->
    <div class="flex items-center space-x-3 self-start md:self-auto">
      <!-- Demo / Live Switcher -->
      <div class="bg-slate-950 p-1 rounded-lg border border-slate-800 flex items-center space-x-1">
        <button
          on:click={() => toggleMode('demo')}
          class="px-3 py-1.5 text-xs font-bold rounded transition-all {mode === 'demo' ? 'bg-violet-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'}"
        >
          Demo Mode
        </button>
        <button
          on:click={() => toggleMode('live')}
          class="px-3 py-1.5 text-xs font-bold rounded transition-all {mode === 'live' ? 'bg-violet-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'}"
        >
          Live Metabase
        </button>
      </div>

      {#if mode === 'live' && connectionError}
        <div class="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/20 px-3 py-1.5 rounded-lg flex items-center space-x-2">
          <span class="h-1.5 w-1.5 rounded-full bg-rose-500 animate-pulse"></span>
          <span>{connectionError}</span>
        </div>
      {/if}
      
      <button
        on:click={refreshDashboard}
        disabled={refreshing || (mode === 'live' && loadingEmbed)}
        class="px-4 py-2 rounded-lg bg-slate-950 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 text-slate-200 font-semibold text-sm transition-colors duration-200 flex items-center space-x-2"
      >
        {#if refreshing}
          <svg class="animate-spin h-4 w-4 text-violet-400" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <span>Refreshing...</span>
        {:else}
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4 text-violet-400">
            <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99" />
          </svg>
          <span>Refresh Data</span>
        {/if}
      </button>
    </div>
  </div>

  <!-- Main Embedding/Dashboard Container -->
  <div class="bg-[#11131c]/50 rounded-2xl border border-slate-800/80 shadow-xl overflow-hidden min-h-[550px] flex flex-col backdrop-blur-sm">
    <!-- Metabase embedded top brand bar -->
    <div class="bg-[#0b0c12]/80 px-6 py-3 border-b border-slate-850/60 flex items-center justify-between">
      <span class="text-xs font-bold text-slate-500 uppercase tracking-widest font-mono">
        {mode === 'demo' ? 'Simulated Metabase Viewer' : 'Embedded Metabase Live View'}
      </span>
      <div class="flex items-center space-x-2">
        <span class="h-2 w-2 rounded-full {mode === 'demo' ? 'bg-violet-500' : 'bg-emerald-500 animate-pulse'}"></span>
        <span class="text-xs font-semibold text-slate-400">
          {mode === 'demo' ? 'Read-Only Mock Connection' : 'Secure JWT Embed Connection (Trino Lakehouse)'}
        </span>
      </div>
    </div>

    {#if mode === 'demo'}
      <!-- Main mockup dashboard metrics -->
      <div class="p-8 flex-grow space-y-8 bg-[#10121a]/80 animate-fade-in">
        <!-- Metric Cards Grid -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div class="bg-[#161924]/60 p-6 rounded-xl border border-slate-800/60 space-y-2 hover:border-slate-700/50 transition-all duration-300">
            <div class="flex items-center justify-between">
              <span class="text-sm font-semibold text-slate-400">Total Sales Revenue</span>
              <span class="text-xs font-bold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded">+15.2%</span>
            </div>
            <div class="text-3xl font-extrabold text-slate-100">$4,235.50</div>
            <p class="text-xs text-slate-500">Aggregated from Iceberg table <span class="font-mono">orders</span></p>
          </div>

          <div class="bg-[#161924]/60 p-6 rounded-xl border border-slate-800/60 space-y-2 hover:border-slate-700/50 transition-all duration-300">
            <div class="flex items-center justify-between">
              <span class="text-sm font-semibold text-slate-400">Completed Orders</span>
              <span class="text-xs font-bold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded">+8.0</span>
            </div>
            <div class="text-3xl font-extrabold text-slate-100">8 orders</div>
            <p class="text-xs text-slate-500">Row count from database sync</p>
          </div>

          <div class="bg-[#161924]/60 p-6 rounded-xl border border-slate-800/60 space-y-2 hover:border-slate-700/50 transition-all duration-300">
            <div class="flex items-center justify-between">
              <span class="text-sm font-semibold text-slate-400">Active E-com Customers</span>
              <span class="text-xs font-bold text-violet-400 bg-violet-500/10 px-2 py-0.5 rounded">Stable</span>
            </div>
            <div class="text-3xl font-extrabold text-slate-100">5 Users</div>
            <p class="text-xs text-slate-500">Distinct emails synced via dlt</p>
          </div>
        </div>

        <!-- Charts / Visualization Grid -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
          <!-- Sales by product chart mockup -->
          <div class="bg-[#161924]/60 p-6 rounded-xl border border-slate-800/60 space-y-4">
            <h4 class="text-sm font-bold text-slate-200">Revenue Contribution by Category</h4>
            <div class="space-y-3">
              <div>
                <div class="flex justify-between text-xs font-semibold text-slate-400 mb-1.5">
                  <span>Electronics</span>
                  <span class="text-slate-100 font-mono">$3,950.00 (93.3%)</span>
                </div>
                <div class="w-full bg-slate-900 rounded-full h-2">
                  <div class="bg-violet-500 h-2 rounded-full" style="width: 93.3%"></div>
                </div>
              </div>
              <div>
                <div class="flex justify-between text-xs font-semibold text-slate-400 mb-1.5">
                  <span>Accessories</span>
                  <span class="text-slate-100 font-mono">$270.00 (6.4%)</span>
                </div>
                <div class="w-full bg-slate-900 rounded-full h-2">
                  <div class="bg-indigo-500 h-2 rounded-full" style="width: 6.4%"></div>
                </div>
              </div>
              <div>
                <div class="flex justify-between text-xs font-semibold text-slate-400 mb-1.5">
                  <span>Books</span>
                  <span class="text-slate-100 font-mono">$15.50 (0.3%)</span>
                </div>
                <div class="w-full bg-slate-900 rounded-full h-2">
                  <div class="bg-emerald-500 h-2 rounded-full" style="width: 0.3%"></div>
                </div>
              </div>
            </div>
          </div>

          <!-- Latest synced orders list -->
          <div class="bg-[#161924]/60 p-6 rounded-xl border border-slate-800/60 space-y-4">
            <h4 class="text-sm font-bold text-slate-200">Synced Orders Feed</h4>
            <div class="divide-y divide-slate-800/60 max-h-48 overflow-y-auto">
              <div class="py-2.5 flex items-center justify-between text-xs">
                <div>
                  <span class="font-bold text-slate-300 font-mono">Order #1</span>
                  <span class="text-slate-500 block">User ID: 1 - Product: Laptop Dell</span>
                </div>
                <span class="font-bold text-emerald-400 font-mono">$1500.00</span>
              </div>
              <div class="py-2.5 flex items-center justify-between text-xs">
                <div>
                  <span class="font-bold text-slate-300 font-mono">Order #3</span>
                  <span class="text-slate-500 block">User ID: 2 - Product: Keyboard Keychron</span>
                </div>
                <span class="font-bold text-emerald-400 font-mono">$240.00</span>
              </div>
              <div class="py-2.5 flex items-center justify-between text-xs">
                <div>
                  <span class="font-bold text-slate-300 font-mono">Order #6</span>
                  <span class="text-slate-500 block">User ID: 5 - Product: Laptop Dell</span>
                </div>
                <span class="font-bold text-emerald-400 font-mono">$1500.00</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    {:else}
      <!-- Live Metabase Embedding Mode -->
      <div class="flex-grow flex flex-col p-4 bg-[#10121a] min-h-[600px] justify-center items-center">
        {#if loadingEmbed}
          <div class="text-slate-400 flex flex-col items-center space-y-3 font-medium">
            <svg class="animate-spin h-8 w-8 text-violet-500" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <span>Generating secure token & loading Metabase dashboard...</span>
          </div>
        {:else if !embedUrl}
          <div class="text-slate-500 text-center max-w-md p-6 space-y-4">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-12 h-12 text-rose-500 mx-auto">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m9-.75a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9 3.75h.008v.008H12v-.008Z" />
            </svg>
            <h4 class="text-base font-bold text-rose-400">{connectionError ? 'Yêu cầu kết nối' : 'Embed URL not generated'}</h4>
            <p class="text-xs leading-relaxed text-slate-400">{connectionError || 'Could not fetch signed token from control plane API. Make sure backend and Metabase containers are fully healthy and running.'}</p>
          </div>
        {:else}
          <iframe
            src={embedUrl}
            title="Metabase Embedded Dashboard"
            frameborder="0"
            width="100%"
            height="650"
            allowtransparency
            class="rounded-xl border border-slate-800/80 flex-grow shadow-2xl animate-fade-in"
          ></iframe>
        {/if}
      </div>
    {/if}
  </div>
</div>
