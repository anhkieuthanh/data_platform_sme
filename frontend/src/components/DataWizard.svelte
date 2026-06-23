<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { activeTenant } from '../stores/tenant';
  import { addToast } from '../stores/toast';
  import { trackEvent } from '../lib/telemetry';
  import { authenticatedFetch } from '../lib/auth';
  import { findArticleByError } from '../lib/guides';

  const dispatch = createEventDispatcher();

  function parseErrorDetail(detail: any): string {
    if (!detail) return '';
    if (Array.isArray(detail)) {
      return detail.map(err => err.msg || JSON.stringify(err)).join(', ');
    }
    if (typeof detail === 'object') {
      return detail.message || JSON.stringify(detail);
    }
    return String(detail);
  }

  let dbType = 'postgresql';
  let host = '';
  let port = '5432';
  let dbName = '';
  let user = '';
  let password = '';
  let telegramChatId = '';
  
  let testingConnection = false;
  let connectionSuccess = false;
  let connectionError = '';
  $: matchedGuide = connectionError ? findArticleByError(connectionError) : null;

  let cleanErrorMessage = '';
  let extractedTip = '';
  $: if (connectionError) {
    const tipMatch = connectionError.match(/\((tip:[^)]+)\)/i);
    if (tipMatch) {
      extractedTip = tipMatch[1];
      cleanErrorMessage = connectionError.replace(tipMatch[0], '').trim();
    } else {
      const simpleTipIndex = connectionError.toLowerCase().indexOf('tip:');
      if (simpleTipIndex !== -1) {
        extractedTip = connectionError.substring(simpleTipIndex);
        cleanErrorMessage = connectionError.substring(0, simpleTipIndex).trim();
      } else {
        extractedTip = '';
        cleanErrorMessage = connectionError;
      }
    }
  } else {
    cleanErrorMessage = '';
    extractedTip = '';
  }
  
  let tables: string[] = [];
  let selectedTables: string[] = [];
  
  let syncing = false;
  let syncProgress = 0;
  let syncComplete = false;
  let syncStartTime = new Date();

  function formatLogTime(secondsOffset: number) {
    const d = new Date(syncStartTime.getTime() + secondsOffset * 1000);
    const hh = String(d.getHours()).padStart(2, '0');
    const mm = String(d.getMinutes()).padStart(2, '0');
    const ss = String(d.getSeconds()).padStart(2, '0');
    return `[${hh}:${mm}:${ss}]`;
  }

  async function testConnection() {
    testingConnection = true;
    connectionSuccess = false;
    connectionError = '';
    trackEvent('db_connection_test_started', { db_type: dbType, host });
    
    try {
      const response = await authenticatedFetch('http://localhost:8000/api/connections/test', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Tenant-ID': $activeTenant.id
        },
        body: JSON.stringify({
          db_type: dbType,
          host: host,
          port: port,
          db_name: dbName,
          username: user,
          password: password
        })
      });
      
      const resData = await response.json();
      if (response.ok) {
        connectionSuccess = true;
        tables = resData.tables;
        selectedTables = [...tables];
        addToast('success', `Connection verified successfully! Discovered ${tables.length} ${dbType === 'mongodb' ? 'collections' : 'tables'}.`);
        trackEvent('db_connection_test_result', { status: 'success', table_count: tables.length });
      } else {
        connectionError = parseErrorDetail(resData.detail) || 'Could not verify database connection.';
        addToast('error', connectionError);
        trackEvent('db_connection_test_result', { status: 'error', error: connectionError });
      }
    } catch (err: any) {
      connectionError = err.message || 'Failed to communicate with API server.';
      addToast('error', connectionError);
      trackEvent('db_connection_test_result', { status: 'error', error: connectionError });
    } finally {
      testingConnection = false;
    }
  }

  async function startSync() {
    syncing = true;
    syncProgress = 10;
    syncComplete = false;
    syncStartTime = new Date();
    trackEvent('ingestion_sync_started', { db_type: dbType, tables: selectedTables });
    
    const progressInterval = setInterval(() => {
      if (syncProgress < 90) {
        syncProgress += 5;
      }
    }, 400);

    try {
      const response = await authenticatedFetch('http://localhost:8000/api/connections/save', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Tenant-ID': $activeTenant.id
        },
        body: JSON.stringify({
          db_type: dbType,
          host: host,
          port: port,
          db_name: dbName,
          username: user,
          password: password,
          tables: selectedTables,
          telegram_chat_id: telegramChatId
        })
      });

      clearInterval(progressInterval);
      const resData = await response.json();
      if (response.ok) {
        syncProgress = 100;
        syncComplete = true;
        addToast('success', 'Data sync started, metadata registered, and scheduler updated!');
        trackEvent('ingestion_sync_result', { status: 'success' });
      } else {
        connectionError = parseErrorDetail(resData.detail) || 'Ingestion sync failed.';
        addToast('error', connectionError);
        trackEvent('ingestion_sync_result', { status: 'error', error: connectionError });
        syncProgress = 0;
      }
    } catch (err: any) {
      clearInterval(progressInterval);
      connectionError = err.message || 'Failed to trigger ingestion.';
      addToast('error', connectionError);
      trackEvent('ingestion_sync_result', { status: 'error', error: connectionError });
      syncProgress = 0;
    } finally {
      syncing = false;
    }
  }

  let prevDbType = dbType;
  $: if (dbType !== prevDbType) {
    if (dbType === 'google_sheets') {
      host = '';
      port = '0';
      dbName = 'google_sheets';
      user = 'google_sheets';
      password = 'google_sheets';
    } else if (dbType === 'mongodb') {
      host = '';
      port = '27017';
      dbName = '';
      user = '';
      password = '';
    } else if (dbType === 'mysql') {
      host = '';
      port = '3306';
      dbName = '';
      user = '';
      password = '';
    } else { // postgresql
      host = '';
      port = '5432';
      dbName = '';
      user = '';
      password = '';
    }
    prevDbType = dbType;
  }
</script>

<div class="space-y-8 max-w-4xl mx-auto p-4">
  <!-- Title section -->
  <div>
    <h2 class="text-2xl font-bold text-slate-100">Data Ingestion Wizard</h2>
    <p class="text-sm text-slate-400">Connect your source database and load it into your Iceberg Lakehouse.</p>
  </div>

  <div class="grid grid-cols-1 md:grid-cols-3 gap-8">
    <!-- Config Form -->
    <div class="md:col-span-2 space-y-6 bg-slate-900/40 p-6 rounded-2xl border border-slate-800 backdrop-blur-sm" data-tour="db-form">
      <h3 class="text-base font-semibold text-slate-200">Database Configuration</h3>
      
      <div class="grid grid-cols-2 gap-4">
        <div class="col-span-2">
          <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="dbType">Source Type</label>
          <select 
            id="dbType"
            bind:value={dbType}
            disabled={testingConnection || syncing}
            class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <option value="postgresql">PostgreSQL</option>
            <option value="mysql">MySQL</option>
            <option value="mongodb">MongoDB (NoSQL)</option>
            <option value="google_sheets">Google Sheets (SaaS)</option>
          </select>
        </div>

        {#if dbType === 'google_sheets'}
          <div class="col-span-2">
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="host">Google Sheets URL / Link</label>
            <input 
              id="host"
              type="text" 
              bind:value={host}
              disabled={testingConnection || syncing}
              placeholder="e.g. https://docs.google.com/spreadsheets/d/..." 
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed"
            />
            <span class="text-[10px] text-slate-500 mt-1.5 block">Note: Ensure the spreadsheet is shared publicly (\"Anyone with the link can view\").</span>
          </div>
          {:else}
          <div>
            <label class='block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2' for='host'>Host</label>
            <input 
              id='host'
              type='text' 
              bind:value={host}
              disabled={testingConnection || syncing}
              placeholder='e.g. localhost' 
              class='w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed'
            />
            {#if dbType === 'mongodb'}
              <span class='text-[10px] text-slate-500 mt-1.5 block'>Tip: Use <code>host.docker.internal</code> to connect to MongoDB running on your macOS Host.</span>
            {/if}
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="port">Port</label>
            <input 
              id="port"
              type="text" 
              bind:value={port}
              disabled={testingConnection || syncing}
              placeholder="e.g. 5432" 
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed"
            />
          </div>

          <div class="col-span-2">
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="dbName">Database Name</label>
            <input 
              id="dbName"
              type="text" 
              bind:value={dbName}
              disabled={testingConnection || syncing}
              placeholder="e.g. ecom_db" 
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed"
            />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="user">Username</label>
            <input 
              id="user"
              type="text" 
              bind:value={user}
              disabled={testingConnection || syncing}
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed"
            />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="password">Password</label>
            <input 
              id="password"
              type="password" 
              bind:value={password}
              disabled={testingConnection || syncing}
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed"
            />
          </div>
      {/if}

      <div class="col-span-2">
        <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="telegramChatId">Telegram Chat ID (Optional for Alerts)</label>
        <input 
          id="telegramChatId"
          type="text" 
          bind:value={telegramChatId}
          disabled={testingConnection || syncing}
          placeholder="e.g. -100223456789 or 123456789"
          class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 disabled:cursor-not-allowed"
        />
      </div>
    </div>

      <div class="pt-4 flex items-center justify-between">
        {#if connectionSuccess}
          <div class="flex items-center space-x-2 text-emerald-400 text-sm">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-5 h-5">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span>Connection verified successfully!</span>
          </div>
        {:else if connectionError}
          <div class="flex flex-col space-y-3 w-full max-w-lg">
            <div class="flex items-start space-x-2 text-rose-400 text-sm">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-5 h-5 flex-shrink-0 mt-0.5">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m9-.75a9 9 0 11-18 0 9 9 0 0118 0zm-9 3.75h.008v.008H12v-.008z" />
              </svg>
              <span>{cleanErrorMessage}</span>
            </div>

            {#if extractedTip}
              <div class="bg-amber-500/10 border border-amber-500/30 rounded-lg p-3 text-xs text-amber-300 space-y-1.5 shadow-md shadow-amber-500/5">
                <div class="flex items-center space-x-1.5 font-bold text-amber-400">
                  <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 113.536 0V21h2v-2.243a4.978 4.978 0 01-1.072-.257" />
                  </svg>
                  <span>Troubleshooting Suggestion (Docker Environment)</span>
                </div>
                <p class="leading-relaxed">{extractedTip}</p>
              </div>
            {/if}

            {#if matchedGuide}
              <button
                on:click={() => dispatch('viewHelp', { articleId: matchedGuide.id })}
                class="self-start text-xs font-bold text-violet-400 hover:text-violet-300 transition-colors border border-violet-500/30 hover:border-violet-500/50 bg-violet-500/10 px-2.5 py-1.5 rounded cursor-pointer flex items-center space-x-1.5"
              >
                <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
                </svg>
                <span>Detailed Guide: {matchedGuide.title}</span>
              </button>
            {/if}
          </div>
        {:else}
          <div></div>
        {/if}

        <button
          id="testConnBtn"
          data-tour="test-btn"
          on:click={testConnection}
          disabled={testingConnection || syncing}
          class="px-5 py-2.5 rounded-lg bg-violet-600 hover:bg-violet-700 disabled:bg-violet-800/50 text-white font-medium text-sm transition-colors duration-200 flex items-center space-x-2 shadow-lg shadow-violet-500/10 disabled:cursor-not-allowed"
        >
          {#if testingConnection}
            <svg class="animate-spin -ml-1 mr-2 h-4 w-4 text-white" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <span>Testing Connection...</span>
          {:else}
            <span>Test Connection</span>
          {/if}
        </button>
      </div>
    </div>

    <!-- Right info/Table Select -->
    <div class="space-y-6">
      <!-- Tables Selection -->
      <div class="bg-slate-900/40 p-6 rounded-2xl border border-slate-800 backdrop-blur-sm h-full flex flex-col justify-between" data-tour="tables-card">
        <div>
          <h3 class="text-base font-semibold text-slate-200 mb-4">Schema Discovery</h3>
          
          {#if tables.length > 0}
            <p class="text-xs text-slate-400 mb-4">Select {dbType === 'mongodb' ? 'collections' : 'tables'} to sync into SeaweedFS (Iceberg format):</p>
            <div class="space-y-2">
              {#each tables as table}
                <label class="flex items-center space-x-3 px-3 py-2.5 rounded-lg bg-slate-950/60 border border-slate-850 hover:border-slate-700 cursor-pointer transition-colors" class:opacity-50={testingConnection || syncing}>
                  <input 
                    type="checkbox" 
                    value={table} 
                    bind:group={selectedTables}
                    disabled={testingConnection || syncing}
                    class="rounded border-slate-800 text-violet-600 focus:ring-violet-500 focus:ring-offset-slate-900 bg-slate-900 disabled:opacity-50 disabled:cursor-not-allowed"
                  />
                  <span class="text-sm font-semibold text-slate-300 font-mono">{table}</span>
                </label>
              {/each}
            </div>
          {:else}
            <div class="text-center py-12 px-4 border-2 border-dashed border-slate-800 rounded-xl">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-8 h-8 mx-auto text-slate-600 mb-3">
                <path stroke-linecap="round" stroke-linejoin="round" d="M20.25 6.375c0 2.278-3.694 4.125-8.25 4.125S3.75 8.653 3.75 6.375m16.5 0c0-2.278-3.694-4.125-8.25-4.125S3.75 4.097 3.75 6.375m16.5 0v11.25c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125V6.375m16.5 0v3.75m-16.5-3.75v3.75m16.5 0c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125V10.125M3.75 10.312v3.75m16.5-3.75v3.75m-16.5 0c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125v-3.75m16.5 0v3.75m-16.5-3.75v3.75" />
              </svg>
              <span class="text-xs text-slate-500 block">No connection verified yet. Run connection test to discover database {dbType === 'mongodb' ? 'collections' : 'tables'}.</span>
            </div>
          {/if}
        </div>

        {#if tables.length > 0}
          <div class="pt-6 border-t border-slate-800/50 mt-6">
            <button
              id="startSyncBtn"
              data-tour="sync-btn"
              on:click={startSync}
              disabled={testingConnection || syncing || selectedTables.length === 0}
              class="w-full py-3 rounded-lg bg-gradient-to-r from-violet-600 to-indigo-600 text-white font-semibold text-sm hover:from-violet-500 hover:to-indigo-500 transition-all shadow-lg shadow-violet-500/20 disabled:from-slate-800 disabled:to-slate-800 disabled:text-slate-500 disabled:cursor-not-allowed"
            >
              {#if syncing}
                <span class="flex items-center justify-center gap-2">
                  <svg class="animate-spin h-4 w-4 text-white" fill="none" viewBox="0 0 24 24">
                    <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                    <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  <span>Syncing ({syncProgress}%)</span>
                </span>
              {:else}
                <span>Start Ingestion Sync</span>
              {/if}
            </button>
          </div>
        {/if}
      </div>
    </div>
  </div>

  <!-- Sync status section -->
  {#if syncing || syncComplete}
    <div class="bg-slate-900/40 p-6 rounded-2xl border border-slate-800 backdrop-blur-sm space-y-4">
      <div class="flex items-center justify-between">
        <h4 class="text-sm font-semibold text-slate-200">Ingestion Execution Plan</h4>
        <span class="text-xs font-semibold px-2.5 py-1 rounded-full {syncComplete ? 'bg-emerald-500/10 text-emerald-400' : 'bg-violet-500/10 text-violet-400'}">
          {syncComplete ? 'Complete' : 'Processing'}
        </span>
      </div>

      <!-- Progress Bar -->
      <div class="w-full bg-slate-950 rounded-full h-2.5 overflow-hidden">
        <div class="bg-gradient-to-r from-violet-500 to-indigo-500 h-2.5 rounded-full transition-all duration-300" style="width: {syncProgress}%"></div>
      </div>

      <!-- Logs -->
      <div class="bg-slate-950/80 p-4 rounded-xl border border-slate-900 font-mono text-xs text-slate-400 space-y-1.5 max-h-48 overflow-y-auto">
        <p class="text-slate-500">{formatLogTime(0)} Starting data load session for tenant: {$activeTenant.name}</p>
        {#if syncProgress >= 20}
          <p class="text-violet-400">{formatLogTime(0)} Calling dlt.pipeline(pipeline_name="{dbType}_to_lakehouse")</p>
        {/if}
        {#if syncProgress >= 40}
          <p class="text-slate-300">
            {formatLogTime(1)} Connection established. Schema discovery found {selectedTables.length} {dbType === 'mongodb' ? 'collections' : (dbType === 'google_sheets' ? 'sheets' : 'tables')}: {selectedTables.join(', ')}.
          </p>
        {/if}
        {#if syncProgress >= 60}
          <p class="text-slate-300">{formatLogTime(2)} Extracting {dbType === 'mongodb' ? 'collections' : (dbType === 'google_sheets' ? 'sheets' : 'tables')} to Parquet files. Writing to local temp buffer...</p>
        {/if}
        {#if syncProgress >= 80}
          <p class="text-slate-300">{formatLogTime(3)} Uploading files to SeaweedFS S3 Gateway: bucket='lakehouse', path='iceberg/tenant_{$activeTenant.id}/{dbName || 'default'}/...'</p>
        {/if}
        {#if syncProgress >= 100}
          <p class="text-emerald-400 font-semibold">{formatLogTime(4)} Sync complete! Registered Iceberg schema in Gravitino metadata catalog.</p>
          <p class="text-emerald-500 font-semibold">{formatLogTime(4)} Trino Catalog sync complete. Metabase workspaces updated.</p>
        {/if}
      </div>
    </div>
  {/if}
</div>
