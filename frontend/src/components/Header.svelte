<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { activeTenant, tenantsStore } from '../stores/tenant';
  import { theme } from '../stores/theme';

  const dispatch = createEventDispatcher();

  export let activeTab: string = 'wizard';
  
  const breadcrumbs: Record<string, string[]> = {
    wizard: ['Workspace', 'Ingestion', 'Data Source Wizard'],
    monitor: ['System', 'Monitoring', 'Workflow status'],
    analytics: ['Workspace', 'Analytics', 'Metabase Dashboard'],
    transforms: ['Workspace', 'Transforms', 'dbt & Alerts'],
    users: ['Admin', 'Identity', 'User Management'],
    billing: ['Admin', 'Billing', 'Pricing Plans'],
    help: ['Support', 'Help Center', 'Documentation'],
  };

  function toggleTheme() {
    theme.update(current => current === 'dark' ? 'light' : 'dark');
  }
</script>

<header class="h-16 border-b border-slate-800 bg-[#0f111a]/85 backdrop-blur-md sticky top-0 z-30 px-8 flex items-center justify-between">
  <!-- Breadcrumb Navigation -->
  <div class="flex items-center space-x-2 text-xs font-medium text-slate-400">
    {#each breadcrumbs[activeTab] || [] as crumb, i}
      {#if i > 0}
        <span class="text-slate-600">/</span>
      {/if}
      <span class={i === breadcrumbs[activeTab].length - 1 ? 'text-violet-400 font-semibold' : ''}>{crumb}</span>
    {/each}
  </div>

  <!-- Status indicators -->
  <div class="flex items-center space-x-4">
    <div class="flex items-center space-x-2 px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/20">
      <span class="h-2 w-2 rounded-full bg-emerald-400 animate-ping"></span>
      <span class="text-xs font-semibold text-emerald-400">System Online</span>
    </div>
    
    <div class="h-8 w-px bg-slate-800"></div>

    <!-- Tenant Switcher Dropdown -->
    <div class="flex items-center space-x-2" data-tour="header-tenant">
      <span class="text-xs text-slate-500 font-semibold uppercase tracking-wider">Tenant:</span>
      <select 
        value={$activeTenant.id}
        on:change={(e) => {
          const selected = $tenantsStore.find(t => t.id === e.currentTarget.value);
          if (selected) activeTenant.set(selected);
        }}
        class="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs font-bold text-slate-200 focus:outline-none focus:border-violet-500 cursor-pointer hover:border-slate-700 transition-colors"
      >
        {#each $tenantsStore as tenant}
          <option value={tenant.id}>{tenant.name}</option>
        {/each}
      </select>
    </div>

    <!-- Theme Toggle Button -->
    <button
      on:click={toggleTheme}
      class="p-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700 transition-colors flex items-center justify-center cursor-pointer"
      title={$theme === 'light' ? 'Chuyển sang giao diện tối' : 'Chuyển sang giao diện sáng'}
    >
      {#if $theme === 'light'}
        <!-- Moon Icon -->
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4">
          <path stroke-linecap="round" stroke-linejoin="round" d="M21.752 15.002A9.72 9.72 0 0 1 18 15.75c-5.385 0-9.75-4.365-9.75-9.75 0-1.33.266-2.597.748-3.752A9.753 9.753 0 0 0 3 11.25C3 16.635 7.365 21 12.75 21a9.753 9.753 0 0 0 9.002-5.998z" />
        </svg>
      {:else}
        <!-- Sun Icon -->
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 3v2.25m0 13.5V21M4.22 4.22l1.59 1.59m12.38 12.38l1.59 1.59M21 12h-2.25m-13.5 0H3m2.22 15.56l1.59-1.59m12.38-12.38l1.59-1.59M12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9z" />
        </svg>
      {/if}
    </button>

    <button
      on:click={() => dispatch('startTour')}
      class="p-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700 transition-colors flex items-center justify-center cursor-pointer"
      title="Hướng dẫn sử dụng"
    >
      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4">
        <path stroke-linecap="round" stroke-linejoin="round" d="M9.879 7.519c1.171-1.025 3.071-1.025 4.242 0 1.172 1.025 1.172 2.687 0 3.712-.203.179-.43.326-.67.442-.745.361-1.45.999-1.45 1.827v.75M21 12a9 9 0 11-18 0 9 9 0 0118 0zm-9 5.25h.008v.008H12v-.008z" />
      </svg>
    </button>
  </div>
</header>
