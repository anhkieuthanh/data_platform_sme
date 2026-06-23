<script lang="ts">
  import { onMount } from 'svelte';
  import { addToast } from '../stores/toast';
  import { keycloak, authenticatedFetch } from '../lib/auth';
  import { trackEvent } from '../lib/telemetry';
  import { theme } from '../stores/theme';

  let workspaceName = '';
  let selectedPlan = 'standard';
  let loadingCheckout = false;
  let simulatedAlert = false;
  let userEmail = '';

  onMount(() => {
    if (keycloak.tokenParsed) {
      userEmail = keycloak.tokenParsed.email || keycloak.tokenParsed.preferred_username || '';
    }
    trackEvent('onboarding_screen_viewed');
  });

  async function handleCreateWorkspace() {
    if (!workspaceName.trim()) {
      addToast('error', 'Please enter a Workspace name before activating.');
      return;
    }

    loadingCheckout = true;
    trackEvent('onboarding_workspace_creation_started', { plan: selectedPlan, workspaceName });

    try {
      const res = await authenticatedFetch('http://localhost:8000/api/billing/checkout', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          plan: selectedPlan,
          workspace_name: workspaceName,
          owner_email: userEmail
        })
      });

      if (res.ok) {
        const data = await res.json();
        if (data.url) {
          addToast('success', 'Redirecting to workspace provisioning portal...');
          if (data.simulated) {
            simulatedAlert = true;
            setTimeout(() => {
              window.location.href = data.url;
            }, 1200);
          } else {
            window.location.href = data.url;
          }
        }
      } else {
        addToast('error', 'Failed to initialize workspace creation. Please try again.');
      }
    } catch (e) {
      console.error(e);
      addToast('error', 'A connection error occurred. Please check your network.');
    } finally {
      if (!simulatedAlert) {
        loadingCheckout = false;
      }
    }
  }

  function toggleTheme() {
    theme.update(current => current === 'dark' ? 'light' : 'dark');
  }
</script>

<div class="min-h-screen bg-slate-950 flex flex-col items-center justify-center p-6 relative overflow-hidden font-sans text-slate-100" class:theme-light={$theme === 'light'}>
  <!-- Background Glow Accents -->
  <div class="absolute -top-40 -left-40 w-96 h-96 rounded-full bg-violet-600/10 blur-3xl pointer-events-none"></div>
  <div class="absolute -bottom-40 -right-40 w-96 h-96 rounded-full bg-amber-500/10 blur-3xl pointer-events-none"></div>

  <!-- Top bar (Logo & Theme toggle) -->
  <div class="absolute top-6 left-6 right-6 flex items-center justify-between z-10">
    <div class="flex items-center space-x-2.5">
      <div class="w-9 h-9 rounded-xl bg-gradient-to-tr from-violet-600 to-amber-500 flex items-center justify-center shadow-lg shadow-violet-500/20">
        <svg class="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
          <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
      </div>
      <span class="font-extrabold text-xl tracking-wider bg-clip-text text-transparent bg-gradient-to-r from-slate-100 to-slate-400">DataFlow</span>
    </div>
    
    <div class="flex items-center space-x-4">
      <button 
        on:click={toggleTheme}
        class="p-2 rounded-lg bg-slate-900 border border-slate-800 hover:border-slate-700 text-slate-400 hover:text-slate-200 transition-colors cursor-pointer"
        aria-label="Toggle Theme"
      >
        {#if $theme === 'dark'}
          <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364-6.364l-.707.707M6.343 17.657l-.707-.707m2.828-9.9a5 5 0 117.072 0l-.707.707M6.343 6.343l.707.707m12.728 12.728l-.707-.707" />
          </svg>
        {:else}
          <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
          </svg>
        {/if}
      </button>
      <button 
        on:click={() => keycloak.logout()}
        class="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-800 text-xs font-semibold text-slate-300 hover:text-white transition-colors cursor-pointer"
      >
        Sign Out
      </button>
    </div>
  </div>

  <!-- Onboarding Card Container -->
  <div class="w-full max-w-3xl bg-[#0f111a]/80 border border-slate-800/80 rounded-2xl p-8 md:p-10 shadow-2xl backdrop-blur-xl relative z-10 space-y-8">
    
    <!-- Welcome Header -->
    <div class="text-center max-w-xl mx-auto space-y-2">
      <h1 class="text-2xl md:text-3xl font-black tracking-tight text-slate-100">Welcome to DataFlow</h1>
      <p class="text-sm text-slate-400">Let's set up your dedicated multi-tenant workspace to orchestrate your data lakehouse.</p>
    </div>

    {#if loadingCheckout}
      <!-- Provisioning Loading State -->
      <div class="py-12 flex flex-col items-center justify-center space-y-6 text-center animate-fade-in">
        <div class="relative w-16 h-16">
          <div class="absolute inset-0 rounded-full border-4 border-violet-500/20"></div>
          <div class="absolute inset-0 rounded-full border-4 border-t-violet-500 animate-spin"></div>
        </div>
        <div class="space-y-2">
          <h3 class="text-lg font-bold text-slate-100">Setting up your Lakehouse environment...</h3>
          <p class="text-xs text-slate-400 max-w-md leading-relaxed">
            {#if simulatedAlert}
              Triggering automated tenant provisioning (generating schemas, cloning dashboards, bounding auth scopes)...
            {:else}
              Redirecting to checkout portal...
            {/if}
          </p>
        </div>
      </div>
    {:else}
      <!-- Workspace Form -->
      <div class="space-y-6">
        <!-- Step 1: Workspace Name -->
        <div class="space-y-2 max-w-md mx-auto">
          <label for="ob-workspace-name" class="block text-xs font-bold text-slate-400 uppercase tracking-wider">Workspace Name</label>
          <input
            id="ob-workspace-name"
            type="text"
            bind:value={workspaceName}
            placeholder="e.g. My Company, Acme Corp"
            class="w-full bg-slate-950 border border-slate-850 focus:border-violet-500 rounded-xl px-4 py-3 text-slate-100 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-violet-500 transition-all font-medium text-sm"
          />
        </div>

        <!-- Submit Button -->
        <div class="pt-6 flex flex-col items-center space-y-3">
          <button
            on:click={handleCreateWorkspace}
            class="px-10 py-3.5 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white font-bold text-sm transition-all shadow-lg shadow-violet-500/20 w-full max-w-md cursor-pointer text-center"
          >
            Create & Activate Workspace
          </button>
          <span class="text-[10px] text-slate-500">Log in account: <strong class="text-slate-400">{userEmail}</strong></span>
        </div>
      </div>
    {/if}
  </div>
</div>

<style>
  /* Localized styles matching our Light/Dark bindings */
  .theme-light {
    background-color: var(--slate-900);
    color: var(--slate-100);
  }
  .theme-light :global(input) {
    background-color: var(--slate-950);
    color: var(--slate-100);
    border-color: var(--slate-850);
  }
  .theme-light :global(input:focus) {
    border-color: var(--color-violet-500);
  }
  .theme-light :global(label) {
    background-color: var(--slate-950);
  }
  .theme-light :global(label.border-amber-500) {
    border-color: #f97316 !important;
    background-color: rgba(249, 115, 22, 0.05);
  }
  .theme-light :global(label.border-violet-500) {
    border-color: #8b5cf6 !important;
    background-color: rgba(139, 92, 246, 0.05);
  }
  .theme-light :global(h1), .theme-light :global(h3), .theme-light :global(span) {
    color: var(--slate-100);
  }
  .theme-light :global(p), .theme-light :global(ul) {
    color: var(--slate-300);
  }
</style>
