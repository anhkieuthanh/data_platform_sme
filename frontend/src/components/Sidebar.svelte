<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { keycloak, logout } from '../lib/auth';
  import { activeTenant } from '../stores/tenant';
  
  const dispatch = createEventDispatcher();
  
  export let activeTab: string = 'wizard';
  
  const menuItems = [
    { id: 'wizard', label: 'Data Source Wizard', icon: 'M12 9v6m3-3H9m12 0a9 9 0 11-18 0 9 9 0 0118 0z' },
    { id: 'monitor', label: 'System Monitor', icon: 'M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z' },
    { id: 'analytics', label: 'Analytics Workspace', icon: 'M7 12l3-3 3 3 4-4M8 21h8a2 2 0 002-2V5a2 2 0 00-2-2H8a2 2 0 00-2 2v14a2 2 0 002 2z' },
    { id: 'ai_copilot', label: 'AI Co-Pilot', icon: 'M8.625 12a.375.375 0 1 1-.75 0 .375.375 0 0 1 .75 0Zm0 0H8.25m4.125 0a.375.375 0 1 1-.75 0 .375.375 0 0 1 .75 0Zm0 0H12m4.125 0a.375.375 0 1 1-.75 0 .375.375 0 0 1 .75 0Zm0 0h-.375M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 0 1-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z' },
    { id: 'transforms', label: 'Transforms & Alerts', icon: 'M3.75 13.5l10.5-11.25L12 10.5h8.25L9.75 21.75 12 13.5H3.75z' },
    { id: 'users', label: 'User Management', icon: 'M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a3 3 0 11-6 0 3 3 0 016 0z' },
    { id: 'help', label: 'Help Center', icon: 'M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253' }
  ];

  let userName = 'Demo SME Admin';
  let userEmail = 'demo@sme-corp.com';
  let userInitials = 'U';

  if (keycloak.tokenParsed) {
    const email = keycloak.tokenParsed.email || keycloak.tokenParsed.preferred_username || '';
    const firstName = keycloak.tokenParsed.given_name || '';
    const lastName = keycloak.tokenParsed.family_name || '';
    userName = `${firstName} ${lastName}`.trim() || email.split('@')[0];
    userEmail = email;
    userInitials = (firstName ? firstName[0] : (lastName ? lastName[0] : email[0])).toUpperCase();
  }
  
  function selectTab(id: string) {
    // If tenant is unprovisioned, restrict switching away from help
    if ($activeTenant.id === 'unprovisioned' && id !== 'help') {
      return;
    }
    dispatch('tabChange', { tab: id });
  }
</script>

<aside class="w-64 bg-[#0d0e12] border-r border-slate-800 text-slate-300 flex flex-col justify-between h-screen sticky top-0">
  <div class="p-6">
    <!-- Platform Brand Logo -->
    <div class="flex items-center space-x-3 mb-8" data-tour="sidebar-brand">
      <div class="h-10 w-10 rounded-xl bg-gradient-to-tr from-violet-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-violet-500/20">
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-6 h-6 text-white">
          <path stroke-linecap="round" stroke-linejoin="round" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
        </svg>
      </div>
      <div>
        <h1 class="text-lg font-bold tracking-tight text-slate-100 bg-clip-text bg-gradient-to-r from-slate-100 to-slate-400">DataFlow</h1>
        <span class="text-xs text-violet-500 font-semibold uppercase tracking-wider">SME Lakehouse</span>
      </div>
    </div>
 
    <!-- Navigation Menu -->
    <nav class="space-y-1.5" data-tour="sidebar-nav">
      {#each menuItems as item}
        <button
          on:click={() => selectTab(item.id)}
          disabled={$activeTenant.id === 'unprovisioned' && item.id !== 'help'}
          class="w-full flex items-center space-x-3 px-4 py-3 rounded-lg text-sm font-medium transition-all duration-200 group relative
          {activeTab === item.id 
            ? 'bg-gradient-to-r from-violet-600/20 to-indigo-600/10 text-violet-400 border-l-4 border-violet-500 pl-3' 
            : ($activeTenant.id === 'unprovisioned' && item.id !== 'help'
              ? 'opacity-40 cursor-not-allowed text-slate-600 border-l-4 border-transparent' 
              : 'hover:bg-slate-800/40 text-slate-400 hover:text-slate-200 border-l-4 border-transparent')}"
        >
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-5 h-5 transition-transform duration-200 group-hover:scale-110">
            <path stroke-linecap="round" stroke-linejoin="round" d={item.icon} />
          </svg>
          <span>{item.label}</span>
          {#if activeTab === item.id}
            <span class="absolute right-3 h-2 w-2 rounded-full bg-violet-400 animate-pulse"></span>
          {/if}
        </button>
      {/each}
    </nav>
  </div>

  <!-- Bottom Panel Info -->
  <div class="p-6 border-t border-slate-800/50 bg-[#090a0d] flex items-center justify-between">
    <div class="flex items-center space-x-3 overflow-hidden">
      <div class="h-9 w-9 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center font-bold text-violet-400 flex-shrink-0">
        {userInitials}
      </div>
      <div class="overflow-hidden">
        <h4 class="text-sm font-semibold text-slate-100 truncate">{userName}</h4>
        <p class="text-xs text-slate-500 truncate">{userEmail}</p>
      </div>
    </div>
    
    {#if keycloak.authenticated}
      <button 
        on:click={logout}
        class="text-slate-500 hover:text-rose-400 transition-colors p-1.5 rounded-lg hover:bg-slate-800/50 cursor-pointer"
        title="Đăng xuất"
      >
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4">
          <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15M12 9l-3 3m0 0l3 3m-3-3h12.75" />
        </svg>
      </button>
    {/if}
  </div>
</aside>

