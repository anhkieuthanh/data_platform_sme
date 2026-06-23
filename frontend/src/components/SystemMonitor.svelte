<script lang="ts">
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import { activeTenant } from '../stores/tenant';
  import { findArticleByError } from '../lib/guides';
  import { addToast } from '../stores/toast';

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

  // Modal delete state
  let showDeleteModal = false;
  let deleteTargetConn: any = null;
  let dropDataCheckbox = false;
  let deletingConnection = false;

  function openDeleteModal(conn: any) {
    deleteTargetConn = conn;
    dropDataCheckbox = false;
    showDeleteModal = true;
  }

  async function confirmDelete() {
    if (!deleteTargetConn) return;
    deletingConnection = true;
    try {
      const res = await authenticatedFetch(`${API_BASE}/${deleteTargetConn.id}?drop_data=${dropDataCheckbox}`, {
        method: 'DELETE',
        headers: { 'X-Tenant-ID': $activeTenant.id }
      });
      if (res.ok) {
        addToast('success', `Đã xóa kết nối nguồn '${deleteTargetConn.db_name}' thành công!`);
        showDeleteModal = false;
        fetchConnections();
        fetchSyncJobs();
      } else {
        const errData = await res.json();
        addToast('error', `Xóa kết nối thất bại: ${errData.detail || 'Lỗi không xác định'}`);
      }
    } catch (e) {
      console.error(e);
      addToast('error', 'Lỗi kết nối khi xóa connection.');
    } finally {
      deletingConnection = false;
    }
  }

  // Modal edit state
  let showEditModal = false;
  let editTargetConn: any = null;
  let editForm = {
    db_type: '',
    host: '',
    port: '',
    db_name: '',
    username: '',
    password: '',
    tables: [] as string[],
    schedule_interval: 'manual',
    telegram_chat_id: ''
  };
  let editDiscoveredTables: string[] = [];
  let testingConnection = false;
  let testSuccess = false;
  let testError = '';
  let savingConnection = false;
  let dropRemovedTablesCheckbox = false;

  function openEditModal(conn: any) {
    editTargetConn = conn;
    editForm = {
      db_type: conn.db_type,
      host: conn.host,
      port: conn.port,
      db_name: conn.db_name,
      username: conn.username,
      password: '', // blank to keep old password unless explicitly typed
      tables: [...conn.tables],
      schedule_interval: conn.schedule_interval || 'manual',
      telegram_chat_id: conn.telegram_chat_id || ''
    };
    editDiscoveredTables = [...conn.tables];
    testSuccess = true; // start as true since saved connection was verified before
    testError = '';
    dropRemovedTablesCheckbox = false;
    showEditModal = true;
  }

  async function testEditConnection() {
    testingConnection = true;
    testError = '';
    testSuccess = false;
    try {
      const res = await authenticatedFetch(`${API_BASE}/${editTargetConn.id}/test`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Tenant-ID': $activeTenant.id
        },
        body: JSON.stringify({
          db_type: editForm.db_type,
          host: editForm.host,
          port: editForm.port,
          db_name: editForm.db_name,
          username: editForm.username,
          password: editForm.password,
          tables: editForm.tables,
          schedule_interval: editForm.schedule_interval,
          telegram_chat_id: editForm.telegram_chat_id
        })
      });
      const data = await res.json();
      if (res.ok) {
        editDiscoveredTables = data.tables || [];
        testSuccess = true;
        addToast('success', 'Kết nối cơ sở dữ liệu thành công!');
      } else {
        testError = data.detail || 'Không thể kết nối đến cơ sở dữ liệu.';
        addToast('error', testError);
      }
    } catch (e: any) {
      testError = e.message || 'Lỗi kiểm tra kết nối.';
      addToast('error', testError);
    } finally {
      testingConnection = false;
    }
  }

  async function saveEditConnection() {
    if (!testSuccess) {
      addToast('warning', 'Vui lòng kiểm tra kết nối thành công trước khi lưu.');
      return;
    }
    savingConnection = true;
    try {
      const res = await authenticatedFetch(`${API_BASE}/${editTargetConn.id}?drop_removed_tables=${dropRemovedTablesCheckbox}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'X-Tenant-ID': $activeTenant.id
        },
        body: JSON.stringify({
          db_type: editForm.db_type,
          host: editForm.host,
          port: editForm.port,
          db_name: editForm.db_name,
          username: editForm.username,
          password: editForm.password,
          tables: editForm.tables,
          schedule_interval: editForm.schedule_interval,
          telegram_chat_id: editForm.telegram_chat_id
        })
      });
      const data = await res.json();
      if (res.ok) {
        addToast('success', 'Đã cập nhật thông tin kết nối và khởi chạy đồng bộ!');
        showEditModal = false;
        fetchConnections();
        fetchSyncJobs();
      } else {
        addToast('error', `Cập nhật thất bại: ${data.detail || 'Lỗi không xác định'}`);
      }
    } catch (e) {
      console.error(e);
      addToast('error', 'Lỗi kết nối khi lưu thông tin.');
    } finally {
      savingConnection = false;
    }
  }

  function toggleTableSelection(table: string) {
    if (editForm.tables.includes(table)) {
      editForm.tables = editForm.tables.filter(t => t !== table);
    } else {
      editForm.tables = [...editForm.tables, table];
    }
  }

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
                  <div class="flex items-center justify-end space-x-2">
                    <button
                      on:click={() => triggerSync(conn.id)}
                      class="px-3.5 py-1.5 text-xs font-bold rounded-lg bg-violet-600 hover:bg-violet-500 text-white shadow-lg hover:shadow-violet-600/20 active:scale-95 transition-all duration-200"
                    >
                      Sync Now
                    </button>
                    <button
                      on:click={() => openEditModal(conn)}
                      class="p-1.5 text-slate-400 hover:text-white bg-slate-800 hover:bg-slate-700 rounded-lg transition-colors border border-slate-750"
                      title="Sửa kết nối"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4">
                        <path stroke-linecap="round" stroke-linejoin="round" d="m16.862 4.487 1.687-1.688a1.875 1.875 0 1 1 2.652 2.652L6.83 20.013a4.5 4.5 0 0 1-1.897 1.13l-2.685.8.8-2.685a4.5 4.5 0 0 1 1.13-1.897L16.863 4.487Zm0 0L19.5 7.125" />
                      </svg>
                    </button>
                    <button
                      on:click={() => openDeleteModal(conn)}
                      class="p-1.5 text-rose-400 hover:text-rose-200 bg-rose-950/30 hover:bg-rose-900/50 rounded-lg transition-colors border border-rose-500/20"
                      title="Xóa kết nối"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-4 h-4">
                        <path stroke-linecap="round" stroke-linejoin="round" d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
                      </svg>
                    </button>
                  </div>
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

<!-- Delete Confirmation Modal -->
{#if showDeleteModal}
  <div class="fixed inset-0 z-50 overflow-y-auto flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm">
    <div class="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-md flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in duration-200">
      <div class="px-6 py-4 border-b border-slate-800/80 flex items-center justify-between bg-slate-950/40">
        <h3 class="text-base font-bold text-slate-100">Xác nhận xóa kết nối</h3>
        <button on:click={() => showDeleteModal = false} class="text-slate-400 hover:text-slate-100">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-6 h-6">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <div class="p-6 space-y-4">
        <p class="text-sm text-slate-300">
          Bạn có chắc chắn muốn xóa kết nối nguồn <span class="font-bold text-violet-400">"{deleteTargetConn?.db_name}"</span>? Hành động này sẽ hủy bỏ các tác vụ đồng bộ liên quan trên Dagster.
        </p>

        <label class="flex items-start space-x-3 cursor-pointer group">
          <input
            type="checkbox"
            bind:checked={dropDataCheckbox}
            class="mt-1 rounded border-slate-700 bg-slate-950 text-violet-600 focus:ring-violet-500"
          />
          <span class="text-xs text-slate-400 group-hover:text-slate-200 transition-colors">
            Xóa cả dữ liệu đã nạp (schema và bảng dữ liệu) trong Lakehouse (Trino) và SeaweedFS S3.
          </span>
        </label>

        {#if dropDataCheckbox}
          <div class="p-3.5 bg-rose-500/10 border border-rose-500/20 rounded-xl text-xs text-rose-300 flex items-start gap-2.5 animate-fade-in">
            <svg class="w-4 h-4 text-rose-400 mt-0.5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            <span>
              <strong>⚠️ Cảnh báo:</strong> Hành động này sẽ xóa vĩnh viễn dữ liệu lịch sử của database này và làm lỗi các báo cáo/DBT liên quan!
            </span>
          </div>
        {/if}
      </div>

      <div class="px-6 py-4 border-t border-slate-800/85 bg-slate-950/40 flex items-center justify-end space-x-3">
        <button
          on:click={() => showDeleteModal = false}
          class="px-4 py-2 text-xs font-semibold rounded-lg bg-slate-850 hover:bg-slate-800 text-slate-200 transition-colors"
        >
          Hủy bỏ
        </button>
        <button
          on:click={confirmDelete}
          disabled={deletingConnection}
          class="px-4 py-2 text-xs font-bold rounded-lg bg-rose-600 hover:bg-rose-500 disabled:bg-rose-800 disabled:opacity-50 text-white flex items-center space-x-1.5 transition-all active:scale-95 cursor-pointer"
        >
          {#if deletingConnection}
            <svg class="animate-spin h-3.5 w-3.5 text-white" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <span>Đang xóa...</span>
          {:else}
            <span>Xác nhận xóa</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- Edit Connection Modal -->
{#if showEditModal}
  <div class="fixed inset-0 z-50 overflow-y-auto flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm">
    <div class="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-2xl flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in duration-200">
      <div class="px-6 py-4 border-b border-slate-800/80 flex items-center justify-between bg-slate-950/40">
        <h3 class="text-base font-bold text-slate-100 font-sans">Sửa đổi kết nối: {editTargetConn?.db_name}</h3>
        <button on:click={() => showEditModal = false} class="text-slate-400 hover:text-slate-100">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-6 h-6">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <div class="p-6 space-y-4 overflow-y-auto max-h-[70vh]">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <!-- DB Type -->
          <div class="space-y-1">
            <span class="text-xs font-semibold text-slate-400 block font-sans">Database Type</span>
            <select
              bind:value={editForm.db_type}
              class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all capitalize font-sans"
            >
              <option value="postgresql">PostgreSQL</option>
              <option value="mysql">MySQL</option>
              <option value="google_sheets">Google Sheets</option>
              <option value="mongodb">MongoDB</option>
            </select>
          </div>

          <!-- Database Name -->
          <div class="space-y-1">
            <span class="text-xs font-semibold text-slate-400 block font-sans">Database/Spreadsheet Name</span>
            <input
              type="text"
              bind:value={editForm.db_name}
              class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all font-mono"
              placeholder="database_name"
            />
          </div>

          <!-- Host -->
          <div class="space-y-1 md:col-span-2">
            <span class="text-xs font-semibold text-slate-400 block font-sans">
              {editForm.db_type === 'google_sheets' ? 'Google Sheet URL' : 'Host / Endpoint'}
            </span>
            <input
              type="text"
              bind:value={editForm.host}
              class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all font-mono"
              placeholder={editForm.db_type === 'google_sheets' ? 'https://docs.google.com/spreadsheets/...' : 'localhost'}
            />
          </div>

          {#if editForm.db_type !== 'google_sheets'}
            <!-- Port -->
            <div class="space-y-1">
              <span class="text-xs font-semibold text-slate-400 block font-sans">Port</span>
              <input
                type="text"
                bind:value={editForm.port}
                class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all font-mono"
                placeholder="5432"
              />
            </div>

            <!-- Username -->
            <div class="space-y-1">
              <span class="text-xs font-semibold text-slate-400 block font-sans">Username</span>
              <input
                type="text"
                bind:value={editForm.username}
                class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all font-mono"
                placeholder="postgres"
              />
            </div>

            <!-- Password -->
            <div class="space-y-1 md:col-span-2">
              <span class="text-xs font-semibold text-slate-400 block font-sans">Password</span>
              <input
                type="password"
                bind:value={editForm.password}
                class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all font-mono"
                placeholder="•••••••• (Để trống nếu giữ nguyên mật khẩu cũ)"
              />
            </div>
          {/if}

          <!-- Schedule Interval -->
          <div class="space-y-1">
            <span class="text-xs font-semibold text-slate-400 block font-sans">Schedule Interval</span>
            <select
              bind:value={editForm.schedule_interval}
              class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all capitalize font-sans"
            >
              <option value="manual">Manual</option>
              <option value="hourly">Hourly</option>
              <option value="daily">Daily</option>
            </select>
          </div>

          <!-- Telegram Chat ID -->
          <div class="space-y-1">
            <span class="text-xs font-semibold text-slate-400 block font-sans">Telegram Chat ID (Alerts)</span>
            <input
              type="text"
              bind:value={editForm.telegram_chat_id}
              class="w-full bg-slate-950 border border-slate-850 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500 transition-all font-mono"
              placeholder="optional"
            />
          </div>
        </div>

        <!-- Test Connection Button & Status -->
        <div class="flex items-center space-x-3 pt-2">
          <button
            type="button"
            on:click={testEditConnection}
            disabled={testingConnection}
            class="px-4 py-2 text-xs font-bold rounded-lg border border-slate-700 bg-slate-950 text-slate-200 hover:bg-slate-850 disabled:opacity-50 flex items-center space-x-1.5 transition-colors active:scale-95 cursor-pointer font-sans"
          >
            {#if testingConnection}
              <svg class="animate-spin h-3.5 w-3.5 text-slate-400" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              <span>Đang kiểm tra...</span>
            {:else}
              <span>Kiểm tra kết nối</span>
            {/if}
          </button>

          {#if testSuccess}
            <span class="text-xs text-emerald-400 font-semibold flex items-center space-x-1 font-sans">
              <span class="h-2 w-2 rounded-full bg-emerald-400 inline-block"></span>
              <span>Kết nối thành công!</span>
            </span>
          {/if}
          {#if testError}
            <span class="text-xs text-rose-400 font-semibold flex items-center space-x-1 font-sans">
              <span class="h-2 w-2 rounded-full bg-rose-400 inline-block"></span>
              <span>Lỗi kết nối</span>
            </span>
          {/if}
        </div>

        <!-- Discovered Tables checkboxes -->
        {#if testSuccess && editDiscoveredTables.length > 0}
          <div class="space-y-2 border-t border-slate-850 pt-4">
            <span class="text-xs font-semibold text-slate-400 block font-sans">Select Tables to Sync</span>
            <div class="grid grid-cols-2 md:grid-cols-3 gap-2 bg-slate-950 p-4 rounded-xl border border-slate-850 max-h-40 overflow-y-auto">
              {#each editDiscoveredTables as table}
                <label class="flex items-center space-x-2 text-xs text-slate-300 hover:text-slate-100 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={editForm.tables.includes(table)}
                    on:change={() => toggleTableSelection(table)}
                    class="rounded border-slate-700 bg-slate-900 text-violet-600 focus:ring-violet-500"
                  />
                  <span class="font-mono">{table}</span>
                </label>
              {/each}
            </div>
          </div>

          <!-- Detect table removal and show drop checkbox -->
          {#if (editTargetConn?.tables || []).some(t => !editForm.tables.includes(t))}
            <div class="space-y-2 border-t border-slate-850 pt-4 animate-slide-down">
              <label class="flex items-start space-x-3 cursor-pointer group">
                <input
                  type="checkbox"
                  bind:checked={dropRemovedTablesCheckbox}
                  class="mt-1 rounded border-slate-700 bg-slate-950 text-violet-600 focus:ring-violet-500"
                />
                <span class="text-xs text-slate-400 group-hover:text-slate-200 transition-colors font-sans">
                  Xóa các bảng đã loại bỏ khỏi Lakehouse (Trino) và SeaweedFS S3.
                </span>
              </label>

              {#if dropRemovedTablesCheckbox}
                <div class="p-3 bg-rose-500/10 border border-rose-500/20 rounded-xl text-xs text-rose-300 flex items-start gap-2 font-sans">
                  <svg class="w-4 h-4 text-rose-400 mt-0.5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                  </svg>
                  <span>
                    Cảnh báo: Các bảng bị bỏ chọn sẽ bị xóa sạch khỏi bộ nhớ Iceberg và S3!
                  </span>
                </div>
              {/if}
            </div>
          {/if}
        {/if}
      </div>

      <div class="px-6 py-4 border-t border-slate-800/85 bg-slate-950/40 flex items-center justify-end space-x-3">
        <button
          on:click={() => showEditModal = false}
          class="px-4 py-2 text-xs font-semibold rounded-lg bg-slate-850 hover:bg-slate-800 text-slate-200 transition-colors font-sans"
        >
          Hủy bỏ
        </button>
        <button
          on:click={saveEditConnection}
          disabled={savingConnection || !testSuccess}
          class="px-4 py-2 text-xs font-bold rounded-lg bg-violet-600 hover:bg-violet-500 disabled:bg-slate-800 disabled:text-slate-500 disabled:opacity-50 text-white flex items-center space-x-1.5 transition-all active:scale-95 font-sans"
        >
          {#if savingConnection}
            <svg class="animate-spin h-3.5 w-3.5 text-white" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <span>Đang lưu...</span>
          {:else}
            <span>Lưu thay đổi</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
