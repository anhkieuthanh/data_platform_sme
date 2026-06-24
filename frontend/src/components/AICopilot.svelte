<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { authenticatedFetch } from '../lib/auth';
  import { activeTenant } from '../stores/tenant';
  import { addToast } from '../stores/toast';
  import { theme } from '../stores/theme';

  interface Message {
    id: string;
    sender: 'user' | 'ai';
    text: string;
    sql?: string;
    suggestedChart?: string;
    queryResult?: {
      columns: string[];
      rows: any[][];
    };
    queryError?: string;
    executing?: boolean;
  }

  let messages: Message[] = [];
  let inputValue = '';
  let loading = false;
  let chatEnd: HTMLDivElement;
  let chartInstances: Record<string, any> = {};

  // AI Configuration State
  let aiProvider = 'local';
  let apiKey = '';
  let modelName = '';
  let connectionTested = false;
  let testingConnection = false;

  function resetTestedStatus() {
    connectionTested = false;
  }

  function changeProvider(provider: string) {
    aiProvider = provider;
    connectionTested = false;
    if (typeof window !== 'undefined') {
      localStorage.setItem('ai_copilot_provider', provider);
      if (provider === 'local') {
        modelName = localStorage.getItem('ai_copilot_model_name_local') || 'lmstudio';
      } else {
        modelName = localStorage.getItem('ai_copilot_model_name_api') || 'llmgate';
      }
    }
  }

  async function testConnection() {
    testingConnection = true;
    connectionTested = false;
    try {
      const response = await authenticatedFetch('http://localhost:8000/api/ai/test-connection', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          provider: aiProvider,
          api_key: aiProvider === 'api' ? apiKey : undefined,
          model: modelName || undefined
        })
      });

      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || 'Không thể kết nối tới dịch vụ AI.');
      }

      const data = await response.json();
      connectionTested = true;
      addToast('success', data.message || 'Kết nối thành công!');
      
      if (typeof window !== 'undefined') {
        localStorage.setItem('ai_copilot_provider', aiProvider);
        localStorage.setItem('ai_copilot_api_key', apiKey);
        localStorage.setItem('ai_copilot_model_name', modelName);
        if (aiProvider === 'local') {
          localStorage.setItem('ai_copilot_model_name_local', modelName);
        } else {
          localStorage.setItem('ai_copilot_model_name_api', modelName);
        }
      }
    } catch (e: any) {
      addToast('error', e.message || 'Kiểm tra kết nối thất bại.');
    } finally {
      testingConnection = false;
    }
  }

  const suggestions = [
    { text: 'Thống kê tổng doanh thu', prompt: 'Tính tổng doanh thu (revenue/amount) nhóm theo danh mục hoặc trạng thái.' },
    { text: 'Xu hướng dữ liệu theo ngày', prompt: 'Thống kê số lượng hoặc tổng giá trị theo ngày trong 30 ngày qua để vẽ biểu đồ đường.' },
    { text: 'Xem 10 dòng dữ liệu mẫu', prompt: 'Liệt kê 10 bản ghi chi tiết đầu tiên để kiểm tra cấu trúc dữ liệu.' }
  ];

  let ChartLib: any;

  onMount(async () => {
    // Load config from localStorage
    if (typeof window !== 'undefined') {
      aiProvider = localStorage.getItem('ai_copilot_provider') || 'local';
      apiKey = localStorage.getItem('ai_copilot_api_key') || '';
      if (aiProvider === 'local') {
        modelName = localStorage.getItem('ai_copilot_model_name_local') || 'lmstudio';
      } else {
        modelName = localStorage.getItem('ai_copilot_model_name_api') || 'llmgate';
      }
    }

    // Load Chart.js dynamically from CDN
    if (typeof window !== 'undefined') {
      if (!(window as any).Chart) {
        const script = document.createElement('script');
        script.src = 'https://cdn.jsdelivr.net/npm/chart.js';
        script.async = true;
        script.onload = () => {
          ChartLib = (window as any).Chart;
        };
        document.head.appendChild(script);
      } else {
        ChartLib = (window as any).Chart;
      }
    }

    // Welcoming message
    messages = [
      {
        id: 'welcome',
        sender: 'ai',
        text: 'Xin chào! Tôi là Trợ lý AI Co-Pilot. Tôi có thể đọc cấu trúc bảng của doanh nghiệp bạn từ Gravitino và dịch câu hỏi tiếng Việt của bạn thành truy vấn SQL chạy trực tiếp trên Trino Lakehouse. Hãy cấu hình loại AI của bạn bên cạnh và thực hiện "Kiểm tra kết nối" thành công để bắt đầu trò chuyện!'
      }
    ];
  });

  async function scrollToBottom() {
    await tick();
    if (chatEnd) {
      chatEnd.scrollIntoView({ behavior: 'smooth' });
    }
  }

  async function handleSend(text: string) {
    if (!text.trim() || loading) return;
    
    const userMsg: Message = {
      id: `msg-${Date.now()}-user`,
      sender: 'user',
      text
    };
    
    messages = [...messages, userMsg];
    inputValue = '';
    loading = true;
    await scrollToBottom();

    try {
      const response = await authenticatedFetch('http://localhost:8000/api/ai/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: text,
          provider: aiProvider,
          api_key: aiProvider === 'api' ? apiKey : undefined,
          model: modelName || undefined
        })
      });

      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || 'Không thể liên lạc với AI Service.');
      }

      const data = await response.json();
      
      const aiMsg: Message = {
        id: `msg-${Date.now()}-ai`,
        sender: 'ai',
        text: data.explanation || 'Dưới đây là câu lệnh SQL được sinh ra:',
        sql: data.sql,
        suggestedChart: data.suggested_chart || 'table'
      };

      messages = [...messages, aiMsg];
    } catch (e: any) {
      addToast('error', e.message || 'Lỗi sinh SQL từ AI.');
      messages = [
        ...messages,
        {
          id: `msg-${Date.now()}-ai-err`,
          sender: 'ai',
          text: `❌ Đã xảy ra lỗi: ${e.message || 'Hệ thống AI tạm thời gián đoạn.'}`
        }
      ];
    } finally {
      loading = false;
      await scrollToBottom();
    }
  }

  async function executeSQL(msgId: string) {
    const idx = messages.findIndex(m => m.id === msgId);
    if (idx === -1 || !messages[idx].sql) return;

    messages[idx].executing = true;
    messages[idx].queryResult = undefined;
    messages[idx].queryError = undefined;
    messages = [...messages];

    try {
      const res = await authenticatedFetch('http://localhost:8000/api/ai/execute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sql: messages[idx].sql })
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Lỗi thực thi SQL.');
      }

      const data = await res.json();
      messages[idx].queryResult = {
        columns: data.columns || [],
        rows: data.rows || []
      };
      
      addToast('success', 'Thực thi câu lệnh SQL thành công!');
      
      // Render chart if applicable
      if (messages[idx].suggestedChart !== 'table') {
        await tick();
        renderChart(msgId, data.columns, data.rows, messages[idx].suggestedChart || 'bar');
      }
    } catch (e: any) {
      messages[idx].queryError = e.message || 'Lỗi không rõ khi truy vấn Trino.';
      addToast('error', e.message || 'Truy vấn thất bại.');
    } finally {
      messages[idx].executing = false;
      messages = [...messages];
      await scrollToBottom();
    }
  }

  function renderChart(msgId: string, columns: string[], rows: any[][], chartType: string) {
    if (!ChartLib) {
      console.warn('Chart.js chưa được tải hoàn tất.');
      return;
    }

    const canvas = document.getElementById(`chart-${msgId}`) as HTMLCanvasElement;
    if (!canvas) return;

    // Destroy existing chart for this message if exists
    if (chartInstances[msgId]) {
      chartInstances[msgId].destroy();
    }

    // Parse labels and values
    // Assume Col 0 is labels, Col 1 is values
    const labels = rows.map(r => String(r[0] !== undefined ? r[0] : ''));
    const dataValues = rows.map(r => Number(r[1] !== undefined ? r[1] : 0));

    const isLightTheme = $theme === 'light';
    const gridColor = isLightTheme ? 'rgba(0,0,0,0.05)' : 'rgba(255,255,255,0.05)';
    const textColor = isLightTheme ? '#475569' : '#94a3b8';

    let bgColors: string[] | string = 'rgba(124, 58, 237, 0.7)'; // Default violet
    let borderColors: string[] | string = 'rgb(124, 58, 237)';
    
    if (chartType === 'pie' || chartType === 'doughnut') {
      bgColors = [
        'rgba(124, 58, 237, 0.7)',
        'rgba(99, 102, 241, 0.7)',
        'rgba(16, 185, 129, 0.7)',
        'rgba(245, 158, 11, 0.7)',
        'rgba(239, 68, 68, 0.7)',
        'rgba(236, 72, 153, 0.7)'
      ];
      borderColors = bgColors.map(c => c.replace('0.7', '1'));
    } else if (chartType === 'line') {
      bgColors = 'rgba(99, 102, 241, 0.1)';
      borderColors = 'rgb(99, 102, 241)';
    }

    chartInstances[msgId] = new ChartLib(canvas, {
      type: chartType === 'pie' ? 'pie' : (chartType === 'line' ? 'line' : 'bar'),
      data: {
        labels,
        datasets: [{
          label: columns[1] || 'Giá trị',
          data: dataValues,
          backgroundColor: bgColors,
          borderColor: borderColors,
          borderWidth: chartType === 'line' ? 3 : 1,
          fill: chartType === 'line',
          tension: 0.3
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: chartType === 'pie' || chartType === 'doughnut',
            labels: { color: textColor }
          }
        },
        scales: chartType === 'pie' ? {} : {
          x: {
            grid: { color: gridColor },
            ticks: { color: textColor }
          },
          y: {
            grid: { color: gridColor },
            ticks: { color: textColor }
          }
        }
      }
    });
  }
</script>

<div class="h-[calc(100vh-12rem)] flex flex-col space-y-4">
  <!-- Top Intro Bar -->
  <div class="flex items-center justify-between border-b border-slate-800 pb-4">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-100 flex items-center space-x-2">
        <span>✨ Trợ lý Dữ liệu AI Co-Pilot</span>
      </h1>
      <p class="text-sm text-slate-400 mt-1">Dịch ngôn ngữ tự nhiên sang SQL và phân tích trực tiếp trên Iceberg Lakehouse.</p>
    </div>
    
    <div class="flex items-center space-x-2 bg-slate-900/60 border border-slate-800 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-400">
      <span class="h-2 w-2 rounded-full bg-indigo-500 animate-pulse"></span>
      <span>Kết nối Trino Active ({$activeTenant.name})</span>
    </div>
  </div>

  <!-- Main Workspace Layout -->
  <div class="flex-grow flex space-x-6 min-h-0">
    <!-- Chat Area -->
    <div class="flex-grow flex flex-col bg-[#11131c]/60 border border-slate-800/80 rounded-2xl p-5 shadow-2xl backdrop-blur-md min-w-0 h-full">
      <!-- Message Stream -->
      <div class="flex-grow overflow-y-auto space-y-5 pr-2 mb-4 scrollbar-thin scrollbar-thumb-slate-800 scrollbar-track-transparent">
        {#each messages as msg}
          <div class="flex flex-col {msg.sender === 'user' ? 'items-end' : 'items-start'}">
            <!-- Message Bubble -->
            <div class="max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-lg
              {msg.sender === 'user' 
                ? 'bg-gradient-to-r from-violet-600 to-indigo-600 text-white rounded-tr-none' 
                : 'bg-slate-900/80 border border-slate-800 text-slate-200 rounded-tl-none'}"
            >
              <p>{msg.text}</p>
              
              <!-- SQL Block Render if exists -->
              {#if msg.sql}
                <div class="mt-3 space-y-2">
                  <div class="flex items-center justify-between bg-slate-950 px-3 py-1.5 rounded-t-lg border-b border-slate-800">
                    <span class="text-[10px] text-slate-400 font-mono">Generated Trino SQL</span>
                    <button 
                      on:click={() => {
                        navigator.clipboard.writeText(msg.sql || '');
                        addToast('success', 'Đã sao chép câu lệnh SQL vào Clipboard!');
                      }}
                      class="text-[10px] text-violet-400 hover:text-violet-300 font-semibold cursor-pointer"
                    >
                      Copy
                    </button>
                  </div>
                  <pre class="bg-slate-950 p-3 rounded-b-lg overflow-x-auto text-xs font-mono text-emerald-400 border border-slate-800"><code>{msg.sql}</code></pre>
                  
                  <!-- Execute Button -->
                  <div class="flex items-center space-x-2 pt-1">
                    <button
                      on:click={() => executeSQL(msg.id)}
                      disabled={msg.executing}
                      class="bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white text-xs font-bold px-3 py-2 rounded-lg transition shadow-md shadow-emerald-500/10 cursor-pointer flex items-center space-x-1.5 disabled:opacity-50"
                    >
                      {#if msg.executing}
                        <span class="h-3.5 w-3.5 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                        <span>Đang chạy...</span>
                      {:else}
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2.5" stroke="currentColor" class="w-3.5 h-3.5">
                          <path stroke-linecap="round" stroke-linejoin="round" d="M5.25 5.653c0-.856.917-1.398 1.667-.986l11.54 6.347a1.125 1.125 0 0 1 0 1.972l-11.54 6.347a1.125 1.125 0 0 1-1.667-.986V5.653Z" />
                        </svg>
                        <span>Chạy truy vấn</span>
                      {/if}
                    </button>
                  </div>
                </div>
              {/if}
            </div>

            <!-- Execution Results Area (Render below bubble) -->
            {#if msg.queryResult || msg.queryError}
              <div class="w-[95%] mt-3 bg-slate-950 border border-slate-800 rounded-xl p-4 space-y-4 shadow-xl">
                <!-- Header -->
                <div class="flex items-center justify-between border-b border-slate-800 pb-2">
                  <span class="text-xs font-semibold text-slate-400">Kết quả truy vấn Trino</span>
                  <span class="text-[10px] text-slate-500">{msg.queryResult?.rows.length || 0} dòng trả về</span>
                </div>

                {#if msg.queryError}
                  <div class="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/20 p-3 rounded-lg font-mono">
                    {msg.queryError}
                  </div>
                {:else if msg.queryResult}
                  <!-- Suggested Chart Render -->
                  {#if msg.suggestedChart !== 'table' && msg.queryResult.rows.length > 0}
                    <div class="h-64 w-full relative">
                      <canvas id="chart-{msg.id}"></canvas>
                    </div>
                  {/if}

                  <!-- Table Render -->
                  <div class="max-h-60 overflow-auto border border-slate-900 rounded-lg">
                    <table class="w-full text-left border-collapse text-xs">
                      <thead class="bg-slate-900 sticky top-0 border-b border-slate-800">
                        <tr>
                          {#each msg.queryResult.columns as col}
                            <th class="p-2.5 font-bold text-slate-300 font-mono">{col}</th>
                          {/each}
                        </tr>
                      </thead>
                      <tbody class="divide-y divide-slate-900">
                        {#each msg.queryResult.rows as row}
                          <tr class="hover:bg-slate-900/40">
                            {#each row as val}
                              <td class="p-2.5 text-slate-400 font-mono whitespace-nowrap">
                                {val === null ? 'NULL' : val}
                              </td>
                            {/each}
                          </tr>
                        {/each}
                      </tbody>
                    </table>
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        {/each}

        {#if loading}
          <div class="flex items-center space-x-2 text-xs text-slate-500 pl-2">
            <span class="h-4 w-4 border-2 border-violet-500 border-t-transparent rounded-full animate-spin"></span>
            <span>AI Co-Pilot đang quét schemas và dịch truy vấn...</span>
          </div>
        {/if}
        <div bind:this={chatEnd}></div>
      </div>

      <!-- Quick suggestions row (only show when no search active) -->
      {#if messages.length === 1 && !loading}
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
          {#each suggestions as sug}
            <button
              on:click={() => handleSend(sug.prompt)}
              disabled={!connectionTested}
              class="text-left bg-slate-900/50 hover:bg-slate-800/50 border border-slate-800/80 p-3 rounded-xl transition duration-200 group cursor-pointer text-xs space-y-1 disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <div class="font-bold text-violet-400 group-hover:text-violet-300">{sug.text}</div>
              <div class="text-slate-500 line-clamp-2">{sug.prompt}</div>
            </button>
          {/each}
        </div>
      {/if}

      <!-- Chat Input Area -->
      <form on:submit|preventDefault={() => handleSend(inputValue)} class="flex items-center space-x-2 border-t border-slate-800/60 pt-4">
        <input
          bind:value={inputValue}
          type="text"
          placeholder={connectionTested ? "Hỏi trợ lý dữ liệu (ví dụ: 'Thống kê tổng doanh thu theo ngày'...)" : "⚠️ Vui lòng cấu hình và kiểm tra kết nối AI thành công để bắt đầu trò chuyện..."}
          disabled={loading || !connectionTested}
          class="flex-grow bg-slate-950 border border-slate-800 focus:border-violet-500 focus:ring-1 focus:ring-violet-500 rounded-xl px-4 py-3 text-sm text-slate-200 outline-none transition disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={loading || !inputValue.trim() || !connectionTested}
          title="Gửi câu hỏi"
          aria-label="Gửi câu hỏi"
          class="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white font-bold p-3 rounded-xl shadow-lg shadow-violet-500/10 hover:shadow-violet-500/20 transition cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2.5" stroke="currentColor" class="w-5 h-5">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 12 3.269 3.125A59.769 59.769 0 0 1 21.485 12 59.768 59.768 0 0 1 3.27 20.875L5.999 12Zm0 0h7.5" />
          </svg>
        </button>
      </form>
    </div>

    <!-- AI Configuration Settings Card -->
    <div class="w-80 flex flex-col bg-[#11131c]/60 border border-slate-800/80 rounded-2xl p-5 shadow-2xl backdrop-blur-md h-full shrink-0 min-w-0">
      <h2 class="text-base font-bold text-slate-100 flex items-center space-x-2 border-b border-slate-800 pb-3 mb-4">
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4 text-violet-400">
          <path stroke-linecap="round" stroke-linejoin="round" d="M9.594 3.94c.09-.542.56-.94 1.11-.94h2.593c.55 0 1.02.398 1.11.94l.213 1.281c.063.374.313.686.645.87.074.04.147.083.22.127.324.196.72.257 1.075.124l1.217-.456a1.125 1.125 0 0 1 1.37.49l1.296 2.247a1.125 1.125 0 0 1-.26 1.43l-1.003.828c-.293.241-.438.613-.43.992a7.723 7.723 0 0 1 0 .255c-.008.378.137.75.43.991l1.004.827c.424.35.534.954.26 1.43l-1.298 2.247a1.125 1.125 0 0 1-1.369.491l-1.217-.456c-.355-.133-.75-.072-1.076.124a6.47 6.47 0 0 1-.22.128c-.331.183-.581.495-.644.869l-.213 1.281c-.09.543-.56.94-1.11.94h-2.594c-.55 0-1.019-.398-1.11-.94l-.213-1.281c-.062-.374-.312-.686-.644-.87a6.52 6.52 0 0 1-.22-.127c-.325-.196-.72-.257-1.076-.124l-1.217.456a1.125 1.125 0 0 1-1.369-.49l-1.297-2.247a1.125 1.125 0 0 1 .26-1.43l1.004-.827c.292-.24.437-.613.43-.991a6.932 6.932 0 0 1 0-.255c.007-.38-.138-.751-.43-.992l-1.004-.827a1.125 1.125 0 0 1-.26-1.43l1.297-2.247a1.125 1.125 0 0 1 1.37-.491l1.216.456c.356.133.751.072 1.076-.124.072-.044.146-.086.22-.128.332-.183.582-.495.644-.869l.214-1.28Z" />
          <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
        </svg>
        <span>Cấu hình AI Co-Pilot</span>
      </h2>

      <div class="space-y-4 flex-grow overflow-y-auto pr-1">
        <div class="space-y-2">
          <span class="text-xs font-semibold text-slate-400 block">Loại kết nối AI</span>
          <div class="grid grid-cols-2 gap-2">
            <button
              type="button"
              on:click={() => changeProvider('local')}
              class="py-2 px-3 rounded-xl text-xs font-bold border transition cursor-pointer {aiProvider === 'local' ? 'bg-violet-600/20 border-violet-500 text-violet-400' : 'bg-slate-900 border-slate-800 text-slate-400 hover:bg-slate-800'}"
            >
              Local (LM Studio)
            </button>
            <button
              type="button"
              on:click={() => changeProvider('api')}
              class="py-2 px-3 rounded-xl text-xs font-bold border transition cursor-pointer {aiProvider === 'api' ? 'bg-violet-600/20 border-violet-500 text-violet-400' : 'bg-slate-900 border-slate-800 text-slate-400 hover:bg-slate-800'}"
            >
              API (LLM Gate)
            </button>
          </div>
        </div>

        {#if aiProvider === 'api'}
          <div class="space-y-1.5">
            <label for="llmgate-api-key" class="text-xs font-semibold text-slate-400">LLM Gate API Key</label>
            <input
              id="llmgate-api-key"
              type="password"
              bind:value={apiKey}
              on:input={resetTestedStatus}
              placeholder="Nhập API Key của bạn..."
              class="w-full bg-slate-950 border border-slate-800 focus:border-violet-500 focus:ring-1 focus:ring-violet-500 rounded-xl px-3 py-2.5 text-xs text-slate-200 outline-none transition"
            />
          </div>
        {/if}

        <div class="space-y-1.5">
          <label for="ai-model-name" class="text-xs font-semibold text-slate-400">Tên Model</label>
          <input
            id="ai-model-name"
            type="text"
            bind:value={modelName}
            on:input={resetTestedStatus}
            placeholder={aiProvider === 'local' ? 'lmstudio' : 'llmgate'}
            class="w-full bg-slate-950 border border-slate-800 focus:border-violet-500 focus:ring-1 focus:ring-violet-500 rounded-xl px-3 py-2.5 text-xs text-slate-200 outline-none transition"
          />
        </div>
      </div>

      <div class="border-t border-slate-800/80 pt-4 mt-4 space-y-3 shrink-0">
        <button
          type="button"
          on:click={testConnection}
          disabled={testingConnection || (aiProvider === 'api' && !apiKey)}
          class="w-full bg-gradient-to-r {connectionTested ? 'from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500' : 'from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500'} text-white text-xs font-bold py-2.5 rounded-xl cursor-pointer transition flex items-center justify-center space-x-1.5 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {#if testingConnection}
            <span class="h-3 w-3 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
            <span>Đang kiểm tra...</span>
          {:else}
            <span>{connectionTested ? '✓ Đã kết nối' : 'Kiểm tra kết nối'}</span>
          {/if}
        </button>

        {#if connectionTested}
          <div class="text-[10px] text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 p-2.5 rounded-lg text-center font-semibold">
            Đã kết nối thành công. Nhập câu hỏi bên dưới để trò chuyện!
          </div>
        {:else}
          <div class="text-[10px] text-amber-400 bg-amber-500/10 border border-amber-500/20 p-2.5 rounded-lg text-center font-semibold">
            ⚠️ Hãy thực hiện kiểm tra kết nối để kích hoạt khung chat.
          </div>
        {/if}
      </div>
    </div>
  </div>
</div>
