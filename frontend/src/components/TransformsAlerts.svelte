<script lang="ts">
  import { onMount } from 'svelte';
  import { authenticatedFetch } from '../lib/auth';
  import { addToast } from '../stores/toast';

  let activeSubTab: 'dbt' | 'alerts' = 'dbt';

  // dbt State
  let dbtModels: Array<{ id: number; name: string; sql_query: string; created_at: string }> = [];
  let selectedDbtModelId: number | null = null;
  let dbtModelName = '';
  let dbtModelSql = '';
  let dbtRunning = false;
  let dbtLogs = '';

  // Alerts State
  let alerts: Array<{
    id: number;
    name: string;
    sql_query: string;
    threshold_condition: string;
    threshold_value: number;
    telegram_chat_id: string | null;
    is_active: bool;
    last_triggered_at: string | null;
  }> = [];
  let selectedAlertId: number | null = null;
  let alertName = '';
  let alertSql = '';
  let alertCondition = 'lt';
  let alertValue = 0;
  let alertTelegramChatId = '';
  let alertIsActive = true;
  let alertTesting = false;
  let alertTestResult: { triggered: boolean; actual_value?: number; message?: string; error?: string } | null = null;

  onMount(async () => {
    await loadDbtModels();
    await loadAlerts();
  });

  // Load dbt Models
  async function loadDbtModels() {
    try {
      const res = await authenticatedFetch('http://localhost:8000/api/dbt/models');
      if (res.ok) {
        dbtModels = await res.json();
      } else {
        addToast('error', 'Không thể tải danh sách dbt models.');
      }
    } catch (e) {
      addToast('error', 'Lỗi kết nối khi tải dbt models.');
    }
  }

  // Load Alerts
  async function loadAlerts() {
    try {
      const res = await authenticatedFetch('http://localhost:8000/api/alerts');
      if (res.ok) {
        alerts = await res.json();
      } else {
        addToast('error', 'Không thể tải danh sách cảnh báo.');
      }
    } catch (e) {
      addToast('error', 'Lỗi kết nối khi tải danh sách cảnh báo.');
    }
  }

  // Select Dbt Model
  function selectDbtModel(model: any) {
    selectedDbtModelId = model.id;
    dbtModelName = model.name;
    dbtModelSql = model.sql_query;
  }

  // Clear Dbt Form for new Model
  function clearDbtForm() {
    selectedDbtModelId = null;
    dbtModelName = '';
    dbtModelSql = '';
  }

  // Save Dbt Model
  async function saveDbtModel() {
    if (!dbtModelName || !dbtModelSql) {
      addToast('error', 'Vui lòng điền tên model và mã SQL.');
      return;
    }

    try {
      const res = await authenticatedFetch('http://localhost:8000/api/dbt/models', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: dbtModelName, sql_query: dbtModelSql })
      });
      if (res.ok) {
        addToast('success', `Đã lưu dbt model ${dbtModelName}!`);
        await loadDbtModels();
        clearDbtForm();
      } else {
        const err = await res.json();
        addToast('error', `Lỗi lưu model: ${err.detail || 'Lỗi không xác định'}`);
      }
    } catch (e) {
      addToast('error', 'Lỗi kết nối khi lưu dbt model.');
    }
  }

  // Delete Dbt Model
  async function deleteDbtModel(id: number) {
    if (!confirm('Bạn có chắc muốn xoá dbt model này?')) return;
    try {
      const res = await authenticatedFetch(`http://localhost:8000/api/dbt/models/${id}`, {
        method: 'DELETE'
      });
      if (res.ok) {
        addToast('success', 'Đã xoá dbt model.');
        await loadDbtModels();
        if (selectedDbtModelId === id) {
          clearDbtForm();
        }
      } else {
        addToast('error', 'Không thể xoá dbt model.');
      }
    } catch (e) {
      addToast('error', 'Lỗi kết nối khi xoá dbt model.');
    }
  }

  // Trigger dbt transformation run
  async function triggerDbtRun() {
    dbtRunning = true;
    dbtLogs = 'Compiling and executing dbt models against Trino/Iceberg. Please wait...\n';
    try {
      const res = await authenticatedFetch('http://localhost:8000/api/dbt/run', {
        method: 'POST'
      });
      const data = await res.json();
      if (res.ok) {
        addToast('success', 'Biến đổi dbt run hoàn tất thành công!');
        dbtLogs = data.stdout || 'dbt run completed successfully with no logs output.';
      } else {
        addToast('error', 'Biến đổi dbt run thất bại.');
        dbtLogs = `ERROR: ${data.detail?.error || 'dbt run failed.'}\n\nSTDOUT:\n${data.detail?.stdout || ''}\n\nSTDERR:\n${data.detail?.stderr || ''}`;
      }
    } catch (e: any) {
      addToast('error', 'Lỗi kết nối khi chạy dbt run.');
      dbtLogs += `Fatal Connection Exception: ${e.message}`;
    } finally {
      dbtRunning = false;
    }
  }

  // Trigger running a single dbt model
  async function runSingleDbtModel(modelName: string) {
    dbtRunning = true;
    dbtLogs = `Compiling and executing single dbt model: ${modelName}. Please wait...\n`;
    try {
      const url = `http://localhost:8000/api/dbt/run?model_name=${encodeURIComponent(modelName)}`;
      const res = await authenticatedFetch(url, {
        method: 'POST'
      });
      const data = await res.json();
      if (res.ok) {
        addToast('success', `Biến đổi dbt model '${modelName}' hoàn tất thành công!`);
        dbtLogs = data.stdout || 'dbt run completed successfully with no logs output.';
      } else {
        addToast('error', `Biến đổi dbt model '${modelName}' thất bại.`);
        dbtLogs = `ERROR: ${data.detail?.error || 'dbt run failed.'}\n\nSTDOUT:\n${data.detail?.stdout || ''}\n\nSTDERR:\n${data.detail?.stderr || ''}`;
      }
    } catch (e: any) {
      addToast('error', `Lỗi kết nối khi chạy dbt model '${modelName}'.`);
      dbtLogs += `Fatal Connection Exception: ${e.message}`;
    } finally {
      dbtRunning = false;
    }
  }

  // Select Alert
  function selectAlert(alert: any) {
    selectedAlertId = alert.id;
    alertName = alert.name;
    alertSql = alert.sql_query;
    alertCondition = alert.threshold_condition;
    alertValue = alert.threshold_value;
    alertTelegramChatId = alert.telegram_chat_id || '';
    alertIsActive = alert.is_active;
    alertTestResult = null;
  }

  // Clear Alert Form for new Alert
  function clearAlertForm() {
    selectedAlertId = null;
    alertName = '';
    alertSql = '';
    alertCondition = 'lt';
    alertValue = 0;
    alertTelegramChatId = '';
    alertIsActive = true;
    alertTestResult = null;
  }

  // Save Alert Rule
  async function saveAlert() {
    if (!alertName || !alertSql) {
      addToast('error', 'Vui lòng điền tên cảnh báo và câu truy vấn SQL.');
      return;
    }

    try {
      const res = await authenticatedFetch('http://localhost:8000/api/alerts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: alertName,
          sql_query: alertSql,
          threshold_condition: alertCondition,
          threshold_value: alertValue,
          telegram_chat_id: alertTelegramChatId || null,
          is_active: alertIsActive
        })
      });
      if (res.ok) {
        addToast('success', `Đã lưu cấu hình cảnh báo '${alertName}'!`);
        await loadAlerts();
        clearAlertForm();
      } else {
        const err = await res.json();
        addToast('error', `Lỗi lưu cảnh báo: ${err.detail || 'Lỗi không xác định'}`);
      }
    } catch (e) {
      addToast('error', 'Lỗi kết nối khi lưu cảnh báo.');
    }
  }

  // Delete Alert Rule
  async function deleteAlert(id: number) {
    if (!confirm('Bạn có chắc muốn xoá quy tắc cảnh báo này?')) return;
    try {
      const res = await authenticatedFetch(`http://localhost:8000/api/alerts/${id}`, {
        method: 'DELETE'
      });
      if (res.ok) {
        addToast('success', 'Đã xoá quy tắc cảnh báo.');
        await loadAlerts();
        if (selectedAlertId === id) {
          clearAlertForm();
        }
      } else {
        addToast('error', 'Không thể xoá quy tắc cảnh báo.');
      }
    } catch (e) {
      addToast('error', 'Lỗi kết nối khi xoá quy tắc cảnh báo.');
    }
  }

  // Test Alert Trigger immediately
  async function testAlertTrigger(id: number) {
    alertTesting = true;
    alertTestResult = null;
    try {
      const res = await authenticatedFetch(`http://localhost:8000/api/alerts/${id}/test`, {
        method: 'POST'
      });
      if (res.ok) {
        alertTestResult = await res.json();
        if (alertTestResult.triggered) {
          addToast('success', 'Cảnh báo khớp ngưỡng và đã kích hoạt gửi Telegram!');
        } else {
          addToast('info', 'Cảnh báo không khớp ngưỡng (không cần gửi Telegram).');
        }
      } else {
        addToast('error', 'Không thể kiểm thử cảnh báo.');
      }
    } catch (e) {
      addToast('error', 'Lỗi kết nối khi test cảnh báo.');
    } finally {
      alertTesting = false;
    }
  }

  function getConditionSymbol(cond: string): string {
    const syms: Record<string, string> = {
      lt: '<',
      gt: '>',
      eq: '=',
      ne: '!=',
      lte: '<=',
      gte: '>='
    };
    return syms[cond] || cond;
  }
</script>

<div class="space-y-6">
  <!-- Top Navigation Tabs (transforms, alerts) -->
  <div class="flex border-b border-slate-800">
    <button
      on:click={() => activeSubTab = 'dbt'}
      class="px-6 py-3 text-sm font-semibold border-b-2 transition-colors cursor-pointer
      {activeSubTab === 'dbt' 
        ? 'border-violet-500 text-violet-400 font-bold' 
        : 'border-transparent text-slate-400 hover:text-slate-200'}"
    >
      🛠️ Data Transformation (dbt Core)
    </button>
    <button
      on:click={() => activeSubTab = 'alerts'}
      class="px-6 py-3 text-sm font-semibold border-b-2 transition-colors cursor-pointer
      {activeSubTab === 'alerts' 
        ? 'border-violet-500 text-violet-400 font-bold' 
        : 'border-transparent text-slate-400 hover:text-slate-200'}"
    >
      🔔 SQL Data Alerts (Telegram)
    </button>
  </div>

  {#if activeSubTab === 'dbt'}
    <!-- DBT TAB VIEW -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
      
      <!-- Left Panel: Model list & compilation control -->
      <div class="lg:col-span-1 space-y-6">
        <div class="bg-slate-900/60 backdrop-blur-md border border-slate-800/80 p-6 rounded-2xl">
          <div class="flex justify-between items-center mb-4">
            <h3 class="font-bold text-slate-100 text-base">dbt SQL Models</h3>
            <button 
              on:click={clearDbtForm}
              class="text-xs bg-slate-800 hover:bg-slate-700 text-violet-400 font-semibold px-2.5 py-1.5 rounded-lg border border-slate-700/50 transition cursor-pointer"
            >
              + Thêm mới
            </button>
          </div>

          <div class="space-y-2 max-h-80 overflow-y-auto pr-1">
            {#if dbtModels.length === 0}
              <div class="text-xs text-slate-500 text-center py-8">
                Chưa có dbt model nào được tạo.
              </div>
            {:else}
              {#each dbtModels as model}
                <div 
                  class="p-3.5 rounded-xl border transition flex justify-between items-center
                  {selectedDbtModelId === model.id 
                    ? 'bg-violet-500/10 border-violet-500 text-violet-400 font-semibold' 
                    : 'bg-slate-950/40 border-slate-800/50 text-slate-300 hover:border-slate-700'}"
                >
                  <button 
                    on:click={() => selectDbtModel(model)}
                    class="text-left flex-grow text-sm font-medium focus:outline-none truncate cursor-pointer"
                  >
                    📄 {model.name}.sql
                  </button>
                  <button
                    on:click|stopPropagation={() => runSingleDbtModel(model.name)}
                    disabled={dbtRunning}
                    class="text-slate-500 hover:text-emerald-400 p-1 mr-1 transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                    title="Chạy riêng model này"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M5.25 5.653c0-.856.917-1.398 1.667-.986l11.54 6.347a1.125 1.125 0 0 1 0 1.972l-11.54 6.347a1.125 1.125 0 0 1-1.667-.986V5.653Z" />
                    </svg>
                  </button>
                  <button
                    on:click|stopPropagation={() => deleteDbtModel(model.id)}
                    class="text-slate-500 hover:text-rose-400 p-1 transition-colors cursor-pointer"
                    title="Xoá model"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4">
                      <path stroke-linecap="round" stroke-linejoin="round" d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
                    </svg>
                  </button>
                </div>
              {/each}
            {/if}
          </div>
        </div>

        <div class="bg-slate-900/60 backdrop-blur-md border border-slate-800/80 p-6 rounded-2xl space-y-4">
          <h4 class="font-bold text-slate-100 text-sm">Thực thi dbt Compiler</h4>
          <p class="text-xs text-slate-400 leading-relaxed">
            Biên dịch và chạy tất cả các dbt SQL model ở trên Trino để tạo ra các bảng tổng hợp/sạch tại schema <b>_analytics</b>.
          </p>
          <button
            on:click={triggerDbtRun}
            disabled={dbtRunning}
            class="w-full bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 disabled:from-slate-800 disabled:to-slate-900 text-white font-semibold py-3 px-4 rounded-xl shadow-lg shadow-violet-500/20 hover:shadow-violet-500/30 transition-all flex items-center justify-center space-x-2 border border-violet-500/20 cursor-pointer disabled:cursor-not-allowed"
          >
            {#if dbtRunning}
              <svg class="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              <span>Đang chạy dbt run...</span>
            {:else}
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-5 h-5">
                <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 13.5l10.5-11.25L12 10.5h8.25L9.75 21.75 12 13.5H3.75z" />
              </svg>
              <span>Chạy dbt Transformations</span>
            {/if}
          </button>
        </div>
      </div>

      <!-- Right Panel: Editor & Logs view -->
      <div class="lg:col-span-2 space-y-6">
        <!-- Editor Form -->
        <div class="bg-slate-900/60 backdrop-blur-md border border-slate-800/80 p-6 rounded-2xl space-y-4">
          <div class="flex justify-between items-center">
            <h3 class="font-bold text-slate-100 text-base">
              {selectedDbtModelId ? 'Edit Model SQL' : 'Create New Model SQL'}
            </h3>
            {#if selectedDbtModelId}
              <span class="text-xs text-violet-400 font-semibold uppercase tracking-wider bg-violet-500/10 px-2.5 py-1 rounded-full border border-violet-500/20">
                Mode: Chỉnh sửa
              </span>
            {/if}
          </div>

          <div class="space-y-3">
            <div>
              <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="modelName">
                Tên Model (Tên tệp tin .sql)
              </label>
              <input
                id="modelName"
                type="text"
                placeholder="ví dụ: revenue_by_day"
                bind:value={dbtModelName}
                disabled={selectedDbtModelId !== null}
                class="w-full bg-slate-950/80 border border-slate-800 focus:border-violet-500 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-violet-500 transition duration-200"
              />
              {#if selectedDbtModelId === null}
                <p class="text-[10px] text-slate-500 mt-1">Chỉ sử dụng chữ cái, chữ số và dấu gạch dưới.</p>
              {/if}
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="modelSql">
                Mã SQL (dbt Select Statement)
              </label>
              <textarea
                id="modelSql"
                placeholder="SELECT date_trunc('day', order_date) as day, sum(total_price) as daily_revenue FROM iceberg_native.tenant_default_sales.orders GROUP BY 1"
                bind:value={dbtModelSql}
                rows="10"
                class="w-full font-mono bg-slate-950/80 border border-slate-800 focus:border-violet-500 rounded-xl p-4 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-violet-500 transition duration-200 leading-relaxed"
              ></textarea>
            </div>

            <div class="flex justify-end space-x-3">
              {#if selectedDbtModelId}
                <button
                  on:click={clearDbtForm}
                  class="bg-slate-800 hover:bg-slate-700 text-slate-300 font-semibold px-4 py-2 rounded-xl text-sm transition cursor-pointer"
                >
                  Huỷ
                </button>
              {/if}
              <button
                on:click={saveDbtModel}
                class="bg-violet-600 hover:bg-violet-500 text-white font-semibold px-6 py-2 rounded-xl text-sm transition cursor-pointer"
              >
                Lưu Model SQL
              </button>
            </div>
          </div>
        </div>

        <!-- Terminal Logs -->
        <div class="bg-slate-950/80 border border-slate-800/80 p-5 rounded-2xl space-y-3">
          <h4 class="font-mono text-xs font-bold text-slate-400 uppercase tracking-wider">dbt compiler console output</h4>
          <pre class="font-mono text-[11px] text-slate-300 bg-slate-950 p-4 rounded-xl h-60 overflow-y-auto border border-slate-900 whitespace-pre-wrap leading-relaxed select-text">
            {dbtLogs || 'Terminal logs are empty. Run transformations to see output.'}
          </pre>
        </div>
      </div>

    </div>
  {/if}

  {#if activeSubTab === 'alerts'}
    <!-- ALERTS TAB VIEW -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
      
      <!-- Left Panel: Alerts List -->
      <div class="lg:col-span-1 space-y-6">
        <div class="bg-slate-900/60 backdrop-blur-md border border-slate-800/80 p-6 rounded-2xl">
          <div class="flex justify-between items-center mb-4">
            <h3 class="font-bold text-slate-100 text-base">Alert Rules</h3>
            <button 
              on:click={clearAlertForm}
              class="text-xs bg-slate-800 hover:bg-slate-700 text-violet-400 font-semibold px-2.5 py-1.5 rounded-lg border border-slate-700/50 transition cursor-pointer"
            >
              + Thêm mới
            </button>
          </div>

          <div class="space-y-3 max-h-[450px] overflow-y-auto pr-1">
            {#if alerts.length === 0}
              <div class="text-xs text-slate-500 text-center py-8">
                Chưa cấu hình cảnh báo nào.
              </div>
            {:else}
              {#each alerts as alert}
                <div 
                  class="p-4 rounded-xl border transition flex flex-col space-y-3
                  {selectedAlertId === alert.id 
                    ? 'bg-violet-500/10 border-violet-500 text-violet-400 font-semibold' 
                    : 'bg-slate-950/40 border-slate-800/50 text-slate-300 hover:border-slate-700'}"
                >
                  <div class="flex justify-between items-start">
                    <button 
                      on:click={() => selectAlert(alert)}
                      class="text-left font-semibold text-sm focus:outline-none truncate hover:text-violet-300 flex-grow cursor-pointer"
                    >
                      🚨 {alert.name}
                    </button>
                    <div class="flex items-center space-x-1.5 ml-2">
                      <span class="h-2 w-2 rounded-full {alert.is_active ? 'bg-emerald-500 animate-pulse' : 'bg-slate-600'}"></span>
                      <button
                        on:click={() => deleteAlert(alert.id)}
                        class="text-slate-500 hover:text-rose-400 p-0.5 transition-colors cursor-pointer"
                        title="Xoá cảnh báo"
                      >
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-3.5 h-3.5">
                          <path stroke-linecap="round" stroke-linejoin="round" d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
                        </svg>
                      </button>
                    </div>
                  </div>

                  <div class="text-[11px] text-slate-400 font-mono bg-black/40 p-2.5 rounded-lg border border-slate-900/60 truncate">
                    Ngưỡng: {getConditionSymbol(alert.threshold_condition)} {alert.threshold_value}
                  </div>

                  <div class="flex justify-between items-center text-[10px] text-slate-500">
                    <span>
                      Triggered: {alert.last_triggered_at ? new Date(alert.last_triggered_at).toLocaleString() : 'Chưa từng'}
                    </span>
                    <button
                      on:click={() => testAlertTrigger(alert.id)}
                      disabled={alertTesting}
                      class="text-[10px] bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-violet-400 hover:text-violet-300 font-semibold px-2 py-1 rounded border border-slate-700 transition cursor-pointer"
                    >
                      Test
                    </button>
                  </div>
                </div>
              {/each}
            {/if}
          </div>
        </div>
      </div>

      <!-- Right Panel: Edit alert rule form & Test results -->
      <div class="lg:col-span-2 space-y-6">
        <div class="bg-slate-900/60 backdrop-blur-md border border-slate-800/80 p-6 rounded-2xl space-y-4">
          <div class="flex justify-between items-center">
            <h3 class="font-bold text-slate-100 text-base">
              {selectedAlertId ? 'Edit Alert Rule' : 'Create New Alert Rule'}
            </h3>
            {#if selectedAlertId}
              <span class="text-xs text-violet-400 font-semibold uppercase tracking-wider bg-violet-500/10 px-2.5 py-1 rounded-full border border-violet-500/20">
                Chỉnh sửa
              </span>
            {/if}
          </div>

          <div class="space-y-4">
            <div class="grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="alertName">
                  Tên quy tắc cảnh báo
                </label>
                <input
                  id="alertName"
                  type="text"
                  placeholder="ví dụ: Doanh thu thấp hơn $500"
                  bind:value={alertName}
                  class="w-full bg-slate-950/80 border border-slate-800 focus:border-violet-500 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-violet-500 transition duration-200"
                />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="alertActive">
                  Trạng thái hoạt động
                </label>
                <div class="flex items-center h-11 bg-slate-950/80 border border-slate-800 rounded-xl px-4">
                  <input
                    id="alertActive"
                    type="checkbox"
                    bind:checked={alertIsActive}
                    class="h-4 w-4 rounded border-slate-800 text-violet-600 focus:ring-violet-500 cursor-pointer"
                  />
                  <label for="alertActive" class="ml-2.5 text-sm text-slate-300 font-medium cursor-pointer">
                    Kích hoạt chạy ngầm định kỳ
                  </label>
                </div>
              </div>
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="alertSql">
                Truy vấn SQL (Trả về một giá trị dòng/cột duy nhất)
              </label>
              <textarea
                id="alertSql"
                placeholder="SELECT sum(total_price) FROM iceberg_native.tenant_default_sales.orders WHERE order_date >= current_date"
                bind:value={alertSql}
                rows="5"
                class="w-full font-mono bg-slate-950/80 border border-slate-800 focus:border-violet-500 rounded-xl p-4 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-violet-500 transition duration-200 leading-relaxed"
              ></textarea>
              <p class="text-[10px] text-slate-500 mt-1">
                Lưu ý: Truy vấn này sẽ được quét định kỳ trên Trino. Giá trị trả về ở cột thứ nhất hàng thứ nhất sẽ được dùng để so khớp.
              </p>
            </div>

            <div class="grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="alertCond">
                  Điều kiện
                </label>
                <select
                  id="alertCond"
                  bind:value={alertCondition}
                  class="w-full bg-slate-950/80 border border-slate-800 focus:border-violet-500 rounded-xl px-4 py-2.5 text-sm text-slate-300 focus:outline-none focus:ring-1 focus:ring-violet-500 transition duration-200 cursor-pointer"
                >
                  <option value="lt">Nhỏ hơn (&lt;)</option>
                  <option value="gt">Lớn hơn (&gt;)</option>
                  <option value="eq">Bằng (=)</option>
                  <option value="ne">Khác (!=)</option>
                  <option value="lte">Nhỏ hơn hoặc bằng (&lt;=)</option>
                  <option value="gte">Lớn hơn hoặc bằng (&gt;=)</option>
                </select>
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="alertVal">
                  Giá trị ngưỡng (Threshold)
                </label>
                <input
                  id="alertVal"
                  type="number"
                  placeholder="500"
                  bind:value={alertValue}
                  class="w-full bg-slate-950/80 border border-slate-800 focus:border-violet-500 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-violet-500 transition duration-200"
                />
              </div>
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1.5" for="alertChat">
                Telegram Chat ID riêng biệt (Tuỳ chọn)
              </label>
              <input
                id="alertChat"
                type="text"
                placeholder="ví dụ: -1002234123456 (để trống nếu dùng chat ID mặc định của kết nối)"
                bind:value={alertTelegramChatId}
                class="w-full bg-slate-950/80 border border-slate-800 focus:border-violet-500 rounded-xl px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-violet-500 transition duration-200"
              />
              <p class="text-[10px] text-slate-500 mt-1">Dùng để phân chia kênh cảnh báo về các group Telegram chuyên trách khác nhau.</p>
            </div>

            <div class="flex justify-end space-x-3 pt-2">
              {#if selectedAlertId}
                <button
                  on:click={clearAlertForm}
                  class="bg-slate-800 hover:bg-slate-700 text-slate-300 font-semibold px-4 py-2 rounded-xl text-sm transition cursor-pointer"
                >
                  Huỷ
                </button>
              {/if}
              <button
                on:click={saveAlert}
                class="bg-violet-600 hover:bg-violet-500 text-white font-semibold px-6 py-2 rounded-xl text-sm transition cursor-pointer"
              >
                Lưu quy tắc cảnh báo
              </button>
            </div>
          </div>
        </div>

        {#if alertTestResult}
          <div 
            class="p-5 rounded-2xl border flex flex-col space-y-2
            {alertTestResult.triggered 
              ? 'bg-rose-950/15 border-rose-500/30 text-rose-200' 
              : 'bg-emerald-950/15 border-emerald-500/30 text-emerald-200'}"
          >
            <div class="flex items-center space-x-2 font-bold text-sm">
              {#if alertTestResult.triggered}
                <span>⚠️ TRANG THÁI KÍCH HOẠT (MATCHED)</span>
              {:else}
                <span>✅ BÌNH THƯỜNG (NOT MATCHED)</span>
              {/if}
            </div>
            
            <p class="text-xs">
              {alertTestResult.message}
            </p>
            
            {#if alertTestResult.actual_value !== undefined}
              <div class="text-xs">
                Giá trị trả về từ Trino: <b>{alertTestResult.actual_value}</b>
              </div>
            {/if}
            {#if alertTestResult.error}
              <div class="text-xs font-mono bg-black/40 p-2.5 rounded-lg border border-rose-900/40 text-rose-300">
                Lỗi: {alertTestResult.error}
              </div>
            {/if}
          </div>
        {/if}
      </div>

    </div>
  {/if}
</div>
