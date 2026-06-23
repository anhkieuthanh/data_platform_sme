<script lang="ts">
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import { activeTenant } from '../stores/tenant';
  import { findArticleByError } from '../lib/guides';

  const dispatch = createEventDispatcher();
  import { authenticatedFetch } from '../lib/auth';

  let connections: any[] = [];
  let syncJobs: any[] = [];
  let loadingConnections = true;
  let loadingJobs = true;
  let pollingInterval: any = null;

  // Modal logs state
  let showLogsModal = false;
  let selectedRunId = '';
  let selectedRunJob = '';
  let runLogs: any[] = [];
  let runLogsStatus = '';
  let friendlyError = '';
  $: matchedGuide = friendlyError ? findArticleByError(friendlyError) : null;
  let loadingLogs = false;
  let logsPollingInterval: any = null;

  const API_BASE = 'http://localhost:8000/api/connections';

  async function fetchConnections() {
    try {
      const res = await authenticatedFetch(API_BASE, {
        headers: { 'X-Tenant-ID': $activeTenant.id }
      });
      if (res.ok) {
        connections = await res.json();
      }
    } catch (e) {
      console.error('Failed to fetch connections', e);
    } finally {
      loadingConnections = false;
    }
  }

  async function fetchSyncJobs() {
    try {
      const res = await authenticatedFetch(`${API_BASE}/sync-jobs`, {
        headers: { 'X-Tenant-ID': $activeTenant.id }
      });
      if (res.ok) {
        syncJobs = await res.json();
      }
    } catch (e) {
      console.error('Failed to fetch sync jobs', e);
    } finally {
      loadingJobs = false;
    }
  }

  async function triggerSync(id: number) {
    try {
      const res = await authenticatedFetch(`${API_BASE}/${id}/trigger`, {
        method: 'POST',
        headers: { 'X-Tenant-ID': $activeTenant.id }
      });
      if (res.ok) {
        await fetchSyncJobs();
      } else {
        alert('Failed to trigger sync');
      }
    } catch (e) {
      console.error(e);
      alert('Error triggering sync');
    }
  }

  async function fetchLogs(runId: string) {
    try {
      const res = await authenticatedFetch(`${API_BASE}/sync-jobs/${runId}/logs`, {
        headers: { 'X-Tenant-ID': $activeTenant.id }
      });
      if (res.ok) {
        const data = await res.json();
        runLogs = data.logs || [];
        runLogsStatus = data.status;
        friendlyError = data.friendly_error || '';
      }
    } catch (e) {
      console.error('Failed to fetch logs', e);
    }
  }

  function openLogs(runId: string, jobName: string) {
    selectedRunId = runId;
    selectedRunJob = jobName;
    showLogsModal = true;
    loadingLogs = true;
    runLogs = [];
    runLogsStatus = '';
    friendlyError = '';

    fetchLogs(runId).finally(() => {
      loadingLogs = false;
    });

    if (logsPollingInterval) clearInterval(logsPollingInterval);
    logsPollingInterval = setInterval(() => {
      fetchLogs(runId);
      if (runLogsStatus === 'SUCCESS' || runLogsStatus === 'FAILURE' || runLogsStatus === 'CANCELED') {
        clearInterval(logsPollingInterval);
      }
    }, 2000);
  }

  function closeLogsModal() {
    showLogsModal = false;
    if (logsPollingInterval) {
      clearInterval(logsPollingInterval);
      logsPollingInterval = null;
    }
  }

  function formatTime(timestamp: number | null) {
    if (!timestamp) return 'N/A';
    const date = new Date(timestamp * 1000);
    return date.toLocaleString('vi-VN', { hour12: false });
  }

  function calculateDuration(start: number | null, end: number | null) {
    if (!start) return 'N/A';
    const endTime = end || Date.now() / 1000;
    const diff = endTime - start;
    return `${diff.toFixed(1)}s`;
  }

  function formatBytes(bytes: number | null) {
    if (bytes === null || bytes === undefined) return 'N/A';
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  }

  function getDurationPercentage(start: number | null, end: number | null) {
    if (!start) return 0;
    const endTime = end || Date.now() / 1000;
    const diff = endTime - start;
    return Math.min(100, (diff / maxDuration) * 100);
  }

  $: maxDuration = Math.max(...syncJobs.map(j => {
    if (!j.start_time) return 0;
    const end = j.end_time || Date.now() / 1000;
    return end - j.start_time;
  }), 1);

  onMount(() => {
    // Poll for jobs every 5 seconds
    pollingInterval = setInterval(() => {
      fetchSyncJobs();
    }, 5000);
  });

  // Refetch connections and jobs when activeTenant changes
  $: if ($activeTenant) {
    loadingConnections = true;
    loadingJobs = true;
    fetchConnections();
    fetchSyncJobs();
  }

  onDestroy(() => {
    if (pollingInterval) clearInterval(pollingInterval);
    if (logsPollingInterval) clearInterval(logsPollingInterval);
  });

  $: activeCount = connections.length;
  $: totalRuns = syncJobs.length;
  $: successCount = syncJobs.filter(j => j.status === 'SUCCESS').length;
  $: successRate = totalRuns > 0 ? Math.round((successCount / totalRuns) * 100) : 100;
</script>

<div class="space-y-8 max-w-6xl mx-auto p-4 animate-fade-in">
  <!-- Title section -->
  <div class="flex items-center justify-between">
    <div>
      <h2 class="text-2xl font-bold text-slate-100">System Monitor</h2>
      <p class="text-sm text-slate-400">Monitor scheduled pipelines, health status, and live orchestration runs on Dagster.</p>
    </div>
    <div class="flex items-center space-x-2 text-xs font-semibold bg-violet-500/10 border border-violet-500/20 text-violet-400 px-3 py-1.5 rounded-full">
      <span>Connected to Dagster Engine v1.6</span>
    </div>
  </div>

  <!-- Stat summary cards -->
  <div class="grid grid-cols-1 md:grid-cols-4 gap-4 animate-slide-up">
    <div class="bg-slate-900/40 p-5 rounded-2xl border border-slate-800/80 backdrop-blur-sm shadow-lg hover:border-slate-700/50 transition-all duration-300">
      <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1">Active Sources</span>
      <span class="text-3xl font-extrabold text-slate-100">{activeCount}</span>
    </div>
    <div class="bg-slate-900/40 p-5 rounded-2xl border border-slate-800/80 backdrop-blur-sm shadow-lg hover:border-slate-700/50 transition-all duration-300">
      <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1">Total Executions</span>
      <span class="text-3xl font-extrabold text-slate-100">{totalRuns}</span>
    </div>
    <div class="bg-slate-900/40 p-5 rounded-2xl border border-slate-800/80 backdrop-blur-sm shadow-lg hover:border-slate-700/50 transition-all duration-300">
      <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1">Success Rate</span>
      <span class="text-3xl font-extrabold text-emerald-400">{successRate}%</span>
    </div>
    <div class="bg-slate-900/40 p-5 rounded-2xl border border-slate-800/80 backdrop-blur-sm shadow-lg hover:border-slate-700/50 transition-all duration-300">
      <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1">Platform Status</span>
      <span class="text-3xl font-extrabold text-slate-100 flex items-center space-x-1.5">
        <span class="h-3 w-3 rounded-full bg-emerald-500 inline-block animate-pulse"></span>
        <span class="text-base text-slate-200">Healthy</span>
      </span>
    </div>
  </div>

  <!-- Active Data Sources list -->
  <div class="bg-slate-900/40 rounded-2xl border border-slate-800/80 backdrop-blur-sm shadow-xl overflow-hidden animate-slide-up" style="animation-delay: 100ms">
    <div class="px-6 py-4 border-b border-slate-850/60 flex items-center justify-between">
      <h3 class="text-base font-semibold text-slate-200">Registered Data Connections</h3>
    </div>
    
    <div class="overflow-x-auto">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b border-slate-850/60 text-xs font-bold text-slate-500 uppercase tracking-wider bg-slate-950/20">
            <th class="px-6 py-4">Database Name</th>
            <th class="px-6 py-4">Type</th>
            <th class="px-6 py-4">Host / Endpoint</th>
            <th class="px-6 py-4">Ingested Tables</th>
            <th class="px-6 py-4">Schedule</th>
            <th class="px-6 py-4 text-right">Actions</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-850/60 text-sm">
          {#if loadingConnections}
            <tr>
              <td colspan="6" class="px-6 py-8 text-center text-slate-400">Loading connections...</td>
            </tr>
          {:else if connections.length === 0}
            <tr>
              <td colspan="6" class="px-6 py-8 text-center text-slate-500">No active data sources registered yet. Complete the Data Source Wizard first.</td>
            </tr>
          {:else}
            {#each connections as conn}
              <tr class="hover:bg-slate-800/10 transition-colors">
                <td class="px-6 py-4 font-semibold text-slate-200">{conn.db_name}</td>
                <td class="px-6 py-4 text-slate-400 font-mono text-xs uppercase">{conn.db_type}</td>
                <td class="px-6 py-4 text-slate-400 font-mono text-xs">{conn.host}:{conn.port}</td>
                <td class="px-6 py-4 text-slate-400">
                  <div class="flex flex-wrap gap-1.5">
                    {#each conn.tables as table}
                      <span class="px-2 py-0.5 rounded bg-slate-950 text-slate-400 border border-slate-850 text-xs font-mono">{table}</span>
                    {/each}
                  </div>
                </td>
                <td class="px-6 py-4">
                  <span class="px-2.5 py-1 rounded bg-violet-500/10 text-violet-400 border border-violet-500/20 text-xs font-semibold capitalize">
                    {conn.schedule_interval}
                  </span>
                </td>
                <td class="px-6 py-4 text-right">
                  <button
                    on:click={() => triggerSync(conn.id)}
                    class="px-3.5 py-1.5 text-xs font-bold rounded-lg bg-violet-600 hover:bg-violet-500 text-white shadow-lg hover:shadow-violet-600/20 active:scale-95 transition-all duration-200"
                  >
                    Sync Now
                  </button>
                </td>
              </tr>
            {/each}
          {/if}
        </tbody>
      </table>
    </div>
  </div>

  <!-- Orchestration History list -->
  <div class="bg-slate-900/40 rounded-2xl border border-slate-800/80 backdrop-blur-sm shadow-xl overflow-hidden animate-slide-up" style="animation-delay: 200ms">
    <div class="px-6 py-4 border-b border-slate-850/60 flex items-center justify-between">
      <h3 class="text-base font-semibold text-slate-200">Execution History (Dagster Run Logs)</h3>
    </div>
    
    <div class="overflow-x-auto">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b border-slate-850/60 text-xs font-bold text-slate-500 uppercase tracking-wider bg-slate-950/20">
            <th class="px-6 py-4">Run ID</th>
            <th class="px-6 py-4">Job Name</th>
            <th class="px-6 py-4">Start Time</th>
            <th class="px-6 py-4">Duration</th>
            <th class="px-6 py-4">Timeline</th>
            <th class="px-6 py-4">Volume (Records / Size)</th>
            <th class="px-6 py-4">Status</th>
            <th class="px-6 py-4 text-right">Logs</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-850/60 text-sm">
          {#if loadingJobs}
            <tr>
              <td colspan="8" class="px-6 py-8 text-center text-slate-400">Loading run logs...</td>
            </tr>
          {:else if syncJobs.length === 0}
            <tr>
              <td colspan="8" class="px-6 py-8 text-center text-slate-500">No pipelines have executed yet.</td>
            </tr>
          {:else}
            {#each syncJobs as job}
              <tr class="hover:bg-slate-800/10 transition-colors">
                <td class="px-6 py-4 font-mono text-xs text-slate-500 select-all">{job.run_id.slice(0, 8)}...</td>
                <td class="px-6 py-4 font-semibold text-slate-200 font-mono text-xs">{job.job_name}</td>
                <td class="px-6 py-4 text-slate-400">{formatTime(job.start_time)}</td>
                <td class="px-6 py-4 text-slate-400 font-mono text-xs">{calculateDuration(job.start_time, job.end_time)}</td>
                <!-- Timeline/Duration Bar -->
                <td class="px-6 py-4">
                  <div class="flex items-center space-x-2">
                    <div class="w-24 bg-slate-950 rounded-full h-1.5 overflow-hidden border border-slate-850/60" title="Duration ratio">
                      <div 
                        class="bg-violet-500 h-full rounded-full transition-all duration-500" 
                        style="width: {getDurationPercentage(job.start_time, job.end_time)}%"
                      ></div>
                    </div>
                    <span class="text-[10px] text-slate-500 font-mono">{getDurationPercentage(job.start_time, job.end_time).toFixed(0)}%</span>
                  </div>
                </td>
                <!-- Data Volume -->
                <td class="px-6 py-4 text-slate-400 font-mono text-xs">
                  {#if job.status === 'SUCCESS' && job.records_count !== null}
                    <div class="flex flex-col">
                      <span class="text-slate-200">{job.records_count} rows</span>
                      <span class="text-[10px] text-slate-500">{formatBytes(job.bytes_synced)}</span>
                    </div>
                  {:else if job.status === 'RUNNING' || job.status === 'STARTED'}
                    <span class="text-violet-400 italic animate-pulse">Syncing...</span>
                  {:else}
                    <span class="text-slate-600">—</span>
                  {/if}
                </td>
                <td class="px-6 py-4">
                  {#if job.status === 'SUCCESS'}
                    <span class="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-xs font-semibold">
                      <span class="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
                      <span>Success</span>
                    </span>
                  {:else if job.status === 'STARTED' || job.status === 'RUNNING'}
                    <span class="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-violet-500/10 text-violet-400 border border-violet-500/20 text-xs font-semibold">
                      <span class="h-1.5 w-1.5 rounded-full bg-violet-400 animate-ping"></span>
                      <span>Running</span>
                    </span>
                  {:else if job.status === 'QUEUED'}
                    <span class="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20 text-xs font-semibold">
                      <span class="h-1.5 w-1.5 rounded-full bg-amber-400"></span>
                      <span>Queued</span>
                    </span>
                  {:else}
                    <span class="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/20 text-xs font-semibold">
                      <span class="h-1.5 w-1.5 rounded-full bg-rose-400"></span>
                      <span>Failed</span>
                    </span>
                  {/if}
                </td>
                <td class="px-6 py-4 text-right">
                  <button
                    on:click={() => openLogs(job.run_id, job.job_name)}
                    class="px-3 py-1.5 text-xs font-semibold rounded bg-slate-950 hover:bg-slate-800 border border-slate-800 hover:border-slate-700 text-slate-300 transition-colors duration-150"
                  >
                    View Logs
                  </button>
                </td>
              </tr>
            {/each}
          {/if}
        </tbody>
      </table>
    </div>
  </div>
</div>

<!-- Modal Logs -->
{#if showLogsModal}
  <div class="fixed inset-0 z-50 overflow-y-auto flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm">
    <div class="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-4xl max-h-[85vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in duration-200">
      
      <!-- Modal header -->
      <div class="px-6 py-4 border-b border-slate-800/80 flex items-center justify-between bg-slate-950/40">
        <div>
          <h3 class="text-base font-bold text-slate-100 font-mono">{selectedRunJob}</h3>
          <p class="text-xs text-slate-400 font-mono mt-0.5">Run ID: {selectedRunId}</p>
        </div>
        <button 
          on:click={closeLogsModal}
          aria-label="Close"
          class="text-slate-400 hover:text-slate-100 transition-colors"
        >
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-6 h-6">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <!-- Error Diagnostics -->
      {#if friendlyError}
        <div class="px-6 py-4 bg-rose-500/10 border-b border-rose-500/20 text-sm text-rose-300 flex items-start gap-3">
          <svg class="w-5.5 h-5.5 text-rose-400 mt-0.5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
          <div class="flex-grow">
            <h4 class="font-bold text-rose-200">Chẩn đoán lỗi (Error Diagnostic):</h4>
            <p class="mt-1 text-xs text-rose-300/90 leading-relaxed">{friendlyError}</p>
            {#if matchedGuide}
              <button
                on:click={() => {
                  closeLogsModal();
                  dispatch('viewHelp', { articleId: matchedGuide.id });
                }}
                class="mt-2 inline-flex items-center space-x-1 text-xs font-bold text-violet-400 hover:text-violet-300 transition-colors border border-violet-500/30 hover:border-violet-500/50 bg-violet-500/10 px-2.5 py-1 rounded cursor-pointer"
              >
                <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
                </svg>
                <span>Hướng dẫn khắc phục: {matchedGuide.title}</span>
              </button>
            {/if}
          </div>
        </div>
      {/if}

      <!-- Live logs terminal -->
      <div class="p-6 flex-grow overflow-y-auto bg-slate-950 font-mono text-xs text-slate-300 min-h-[400px] max-h-[500px] space-y-2 select-all shadow-inner">
        {#if loadingLogs}
          <div class="flex items-center justify-center h-full text-slate-500">
            <svg class="animate-spin h-5 w-5 text-violet-500 mr-2" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <span>Loading log stream from Dagster...</span>
          </div>
        {:else if runLogs.length === 0}
          <div class="flex items-center justify-center h-full text-slate-500">No logs found for this run.</div>
        {:else}
          {#each runLogs as log}
            <div class="flex items-start space-x-2 py-0.5 border-b border-slate-900/40 leading-relaxed">
              <span class="text-slate-500 whitespace-nowrap select-none">[{formatTime(log.timestamp).split(' ')[1]}]</span>
              
              {#if log.level === 'ERROR'}
                <span class="text-rose-500 font-bold whitespace-nowrap select-none">[ERROR]</span>
                <span class="text-rose-400 break-all">{log.message}</span>
              {:else if log.level === 'WARNING'}
                <span class="text-amber-500 font-bold whitespace-nowrap select-none">[WARN]</span>
                <span class="text-amber-400 break-all">{log.message}</span>
              {:else if log.level === 'DEBUG'}
                <span class="text-slate-500 font-medium whitespace-nowrap select-none">[DEBUG]</span>
                <span class="text-slate-400 break-all">{log.message}</span>
              {:else}
                <span class="text-sky-500 font-bold whitespace-nowrap select-none">[INFO]</span>
                <span class="text-slate-200 break-all">{log.message}</span>
              {/if}
            </div>
          {/each}
        {/if}
      </div>

      <!-- Modal footer -->
      <div class="px-6 py-4 border-t border-slate-800/85 bg-slate-950/40 flex items-center justify-between">
        <div class="flex items-center space-x-2 text-xs font-semibold">
          <span class="text-slate-500">Status:</span>
          {#if runLogsStatus === 'SUCCESS'}
            <span class="text-emerald-400">SUCCESS</span>
          {:else if runLogsStatus === 'RUNNING' || runLogsStatus === 'STARTED'}
            <span class="text-violet-400 animate-pulse">RUNNING...</span>
          {:else if runLogsStatus === 'QUEUED'}
            <span class="text-amber-400">QUEUED</span>
          {:else}
            <span class="text-rose-400">{runLogsStatus}</span>
          {/if}
        </div>
        <button 
          on:click={closeLogsModal}
          class="px-4 py-2 text-xs font-semibold rounded-lg bg-slate-850 hover:bg-slate-800 text-slate-200 transition-colors"
        >
          Close
        </button>
      </div>

    </div>
  </div>
{/if}
