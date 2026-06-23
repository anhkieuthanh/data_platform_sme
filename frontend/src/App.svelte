<script lang="ts">
  import { onMount } from 'svelte';
  import Sidebar from './components/Sidebar.svelte';
  import Header from './components/Header.svelte';
  import DataWizard from './components/DataWizard.svelte';
  import SystemMonitor from './components/SystemMonitor.svelte';
  import AnalyticsWorkspace from './components/AnalyticsWorkspace.svelte';
  import UserManagement from './components/UserManagement.svelte';
  import HelpCenter from './components/HelpCenter.svelte';
  import TransformsAlerts from './components/TransformsAlerts.svelte';
  import AICopilot from './components/AICopilot.svelte';
  import Toasts from './components/Toasts.svelte';
  import OnboardingTour from './components/OnboardingTour.svelte';
  import FeedbackModal from './components/FeedbackModal.svelte';
  import OnboardingWorkspace from './components/OnboardingWorkspace.svelte';
  import { initTelemetry, trackEvent } from './lib/telemetry';
  import { activeTenant, initializeTenantsFromAuth } from './stores/tenant';
  import { addToast } from './stores/toast';
  import { keycloak } from './lib/auth';
  import { loadCrisp, setCrispUser } from './lib/crisp';
  import { theme } from './stores/theme';

  let activeTab = 'wizard';
  let tourOpen = false;
  let feedbackOpen = false;
  let helpArticleId = '';
  let crispActive = false;

  // Synchronize user context with Crisp chat dynamically when active tenant changes
  $: if (keycloak.authenticated && keycloak.tokenParsed && $activeTenant && $activeTenant.id) {
    const email = keycloak.tokenParsed.email || keycloak.tokenParsed.preferred_username || '';
    const firstName = keycloak.tokenParsed.given_name || '';
    const lastName = keycloak.tokenParsed.family_name || '';
    const nickname = `${firstName} ${lastName}`.trim() || email.split('@')[0];
    if (typeof window !== 'undefined' && (window as any).$crisp) {
      setCrispUser(email, nickname, $activeTenant.id);
      crispActive = true;
    }
  }

  onMount(async () => {
    initTelemetry();
    
    // Initialize active tenant from Keycloak token
    await initializeTenantsFromAuth();
    
    // If tenant is unprovisioned, default to wizard
    if ($activeTenant.id === 'unprovisioned') {
      activeTab = 'wizard';
    } else {
      // Load tab from localStorage
      const savedTab = localStorage.getItem('dataflow_active_tab');
      if (savedTab) {
        activeTab = savedTab;
      }
    }

    // Check query params for billing success
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get('billing_success') === 'true') {
      addToast('success', 'Thanh toán thành công! Workspace và tài nguyên đã được cấp phát.');
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    // Initialize Crisp Support Chat if authenticated
    if (keycloak.authenticated && keycloak.tokenParsed) {
      crispActive = loadCrisp();
      const email = keycloak.tokenParsed.email || keycloak.tokenParsed.preferred_username || '';
      const firstName = keycloak.tokenParsed.given_name || '';
      const lastName = keycloak.tokenParsed.family_name || '';
      const nickname = `${firstName} ${lastName}`.trim() || email.split('@')[0];
      setCrispUser(email, nickname, $activeTenant.id);
    }
    
    trackEvent('app_loaded', { initial_tab: activeTab });
  });

  function handleTabChange(event: CustomEvent<{ tab: string }>) {
    const oldTab = activeTab;
    activeTab = event.detail.tab;
    localStorage.setItem('dataflow_active_tab', activeTab);
    
    trackEvent('navigation_tab_changed', { 
      from_tab: oldTab, 
      to_tab: activeTab 
    });
  }

  function handleViewHelp(event: CustomEvent<{ articleId: string }>) {
    helpArticleId = event.detail.articleId;
    activeTab = 'help';
    trackEvent('navigation_redirect_to_help', { article_id: helpArticleId });
  }
</script>

{#if $activeTenant.id === 'unprovisioned'}
  <OnboardingWorkspace />
{:else}
  <div class="flex bg-[#090a0f] text-slate-100 min-h-screen font-sans antialiased" class:theme-light={$theme === 'light'}>
    <!-- Left Navigation Sidebar -->
    <Sidebar {activeTab} on:tabChange={handleTabChange} />

    <!-- Main Viewport Area -->
    <div class="flex-grow flex flex-col min-h-screen overflow-y-auto">
      <!-- Glassmorphism Top Header -->
      <Header {activeTab} on:startTour={() => tourOpen = true} />

      <!-- Dashboard Content Wrapper -->
      <main class="flex-grow p-8 bg-gradient-to-b from-[#0f111a] to-[#07080c]">
        {#if activeTab === 'wizard'}
          <DataWizard on:viewHelp={handleViewHelp} />
        {:else if activeTab === 'monitor'}
          <SystemMonitor on:viewHelp={handleViewHelp} />
        {:else if activeTab === 'analytics'}
          <AnalyticsWorkspace />
        {:else if activeTab === 'ai_copilot'}
          <AICopilot />
        {:else if activeTab === 'transforms'}
          <TransformsAlerts />
        {:else if activeTab === 'users'}
          <UserManagement />
        {:else if activeTab === 'help'}
          <HelpCenter bind:selectedArticleId={helpArticleId} />
        {/if}
      </main>
    </div>
  </div>

  <OnboardingTour bind:activeTab bind:isOpen={tourOpen} />

  <button
    on:click={() => {
      feedbackOpen = true;
      trackEvent('feedback_modal_opened');
    }}
    class="fixed bottom-6 z-40 bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white font-semibold text-sm px-4 py-2.5 rounded-full shadow-lg shadow-violet-500/20 hover:shadow-violet-500/30 transition-all flex items-center space-x-2 border border-violet-500/30 group cursor-pointer"
    class:right-6={!crispActive}
    class:right-24={crispActive}
  >
    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4 transition-transform duration-200 group-hover:scale-110">
      <path stroke-linecap="round" stroke-linejoin="round" d="M7.5 8.25h9m-9 3H12m-9.75 1.51c0 1.6 1.123 2.994 2.707 3.227 1.129.166 2.27.293 3.423.379.35.026.67.21.865.501L12 21l2.755-4.133a1.14 1.14 0 0 1 .865-.501 48.172 48.172 0 0 0 3.423-.379c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0 0 12 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018Z" />
    </svg>
    <span>Feedback</span>
  </button>

  <FeedbackModal bind:isOpen={feedbackOpen} />
{/if}

<Toasts />

<style>
  :global(body) {
    background-color: #090a0f;
    margin: 0;
    padding: 0;
  }
</style>

