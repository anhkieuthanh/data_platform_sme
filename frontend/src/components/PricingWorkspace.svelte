<script lang="ts">
  import { onMount } from 'svelte';
  import { activeTenant, tenantsStore, initializeTenantsFromAuth } from '../stores/tenant';
  import { addToast } from '../stores/toast';
  import { keycloak, authenticatedFetch } from '../lib/auth';
  import { trackEvent } from '../lib/telemetry';

  let workspaceName = '';
  let selectedPlan = 'pro';
  let loadingCheckout = false;
  let simulatedAlert = false;
  
  // Status check variables
  let currentWorkspaces: any[] = [];
  let userEmail = '';

  onMount(async () => {
    if (keycloak.tokenParsed) {
      userEmail = keycloak.tokenParsed.email || keycloak.tokenParsed.preferred_username || '';
      fetchWorkspaces();
    }
  });

  async function fetchWorkspaces() {
    if (!userEmail) return;
    try {
      const res = await authenticatedFetch(`http://localhost:8000/api/billing/workspace-status?email=${encodeURIComponent(userEmail)}`);
      if (res.ok) {
        currentWorkspaces = await res.json();
      }
    } catch (e) {
      console.error(e);
    }
  }

  async function handleCheckout(plan: string) {
    if (!workspaceName.trim()) {
      addToast('error', 'Vui lòng nhập tên Workspace trước khi chọn gói.');
      return;
    }

    selectedPlan = plan;
    loadingCheckout = true;
    trackEvent('checkout_started', { plan, workspaceName });

    try {
      const res = await authenticatedFetch('http://localhost:8000/api/billing/checkout', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          plan,
          workspace_name: workspaceName,
          owner_email: userEmail
        })
      });

      if (res.ok) {
        const data = await res.json();
        if (data.url) {
          addToast('success', 'Đang chuyển hướng tới cổng thanh toán...');
          if (data.simulated) {
            simulatedAlert = true;
            setTimeout(() => {
              window.location.href = data.url;
            }, 1000);
          } else {
            window.location.href = data.url;
          }
        }
      } else {
        addToast('error', 'Không thể tạo phiên thanh toán. Vui lòng thử lại.');
      }
    } catch (e) {
      console.error(e);
      addToast('error', 'Có lỗi kết nối xảy ra.');
    } finally {
      loadingCheckout = false;
    }
  }
</script>

<div class="space-y-8">
  <!-- Title / Intro -->
  <div class="relative overflow-hidden rounded-2xl bg-gradient-to-r from-violet-900/40 via-indigo-900/20 to-slate-900/40 p-8 border border-violet-500/20 backdrop-blur-xl">
    <div class="relative z-10 max-w-2xl">
      <h2 class="text-3xl font-extrabold text-white tracking-tight">Kích Hoạt Workspace & Quản Lý Gói Cước</h2>
      <p class="mt-3 text-slate-300 leading-relaxed">
        Thiết lập Không gian làm việc (Workspace) đa tenant của bạn trong vài giây. Tự động liên kết Keycloak SSO, đồng bộ dữ liệu hồ băng Iceberg qua Trino và cấp phát Dashboard Metabase mẫu.
      </p>
    </div>
    <!-- Visual background glow -->
    <div class="absolute right-0 top-0 -mr-20 -mt-20 w-80 h-80 rounded-full bg-violet-600/10 blur-3xl pointer-events-none"></div>
  </div>

  {#if currentWorkspaces.length > 0}
    <!-- Managed Workspaces Table -->
    <div class="bg-[#0f111a]/80 border border-slate-800 rounded-xl p-6 backdrop-blur-md">
      <h3 class="text-lg font-bold text-white mb-4 flex items-center space-x-2">
        <svg class="w-5 h-5 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
        </svg>
        <span>Danh sách Workspace đã kích hoạt của bạn ({userEmail})</span>
      </h3>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-sm text-slate-300">
          <thead class="bg-slate-900/50 text-slate-400 uppercase text-xs tracking-wider border-b border-slate-800">
            <tr>
              <th class="py-3 px-4">Workspace ID</th>
              <th class="py-3 px-4">Tên Workspace</th>
              <th class="py-3 px-4">Gói cước</th>
              <th class="py-3 px-4">Trạng thái</th>
              <th class="py-3 px-4">Ngày tạo</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-800/50">
            {#each currentWorkspaces as ws}
              <tr class="hover:bg-slate-800/10 transition-colors">
                <td class="py-4 px-4 font-mono text-violet-400">{ws.id}</td>
                <td class="py-4 px-4 font-semibold text-white">{ws.name}</td>
                <td class="py-4 px-4">
                  <span class="px-2.5 py-1 rounded-full text-xs font-semibold uppercase 
                    {ws.plan === 'pro' ? 'bg-violet-500/10 text-violet-400 border border-violet-500/20' : 'bg-slate-500/10 text-slate-400 border border-slate-700'}">
                    {ws.plan === 'pro' ? 'Pro Plan' : 'Free Trial'}
                  </span>
                </td>
                <td class="py-4 px-4">
                  <div class="flex items-center space-x-1.5">
                    <span class="h-2.5 w-2.5 rounded-full {ws.status === 'active' ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}"></span>
                    <span class="font-medium text-slate-200 capitalize">{ws.status}</span>
                  </div>
                </td>
                <td class="py-4 px-4 text-slate-500">{new Date(ws.created_at).toLocaleDateString('vi-VN')}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </div>
  {/if}

  <!-- Creation form and cards -->
  <div class="bg-[#0f111a]/80 border border-slate-800 rounded-xl p-8 backdrop-blur-md space-y-6">
    <div class="max-w-md space-y-2">
      <label for="workspace-name" class="block text-sm font-bold text-slate-300 uppercase tracking-wider">Tên công ty / Workspace mới</label>
      <input
        id="workspace-name"
        type="text"
        bind:value={workspaceName}
        placeholder="Ví dụ: SME Corp, Alpha Logistics"
        class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-3 text-slate-100 placeholder-slate-600 focus:outline-none focus:border-violet-500 focus:ring-1 focus:ring-violet-500 transition-all font-medium"
      />
    </div>

    <div class="grid grid-cols-1 md:grid-cols-3 gap-6 pt-4">
      <!-- Trial card -->
      <div class="relative bg-slate-950/60 border border-slate-800 rounded-xl p-6 flex flex-col justify-between hover:border-slate-700 transition-all group">
        <div>
          <h4 class="text-lg font-bold text-white">Free Trial</h4>
          <p class="text-xs text-slate-500 mt-1">Dùng thử trải nghiệm không rủi ro</p>
          <div class="mt-4 flex items-baseline text-white">
            <span class="text-3xl font-extrabold">$0</span>
            <span class="text-slate-500 ml-1 text-sm">/ 14 ngày</span>
          </div>
          <ul class="mt-6 space-y-2.5 text-xs text-slate-400">
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Cô lập schema Trino riêng biệt</span>
            </li>
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Giới hạn 1 Data Source</span>
            </li>
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Embedded Metabase Dashboard</span>
            </li>
          </ul>
        </div>
        <button
          on:click={() => handleCheckout('free_trial')}
          disabled={loadingCheckout}
          class="mt-8 w-full bg-slate-900 hover:bg-slate-800 border border-slate-800 hover:border-slate-700 text-white font-semibold py-2.5 rounded-lg text-sm transition-all cursor-pointer flex items-center justify-center space-x-2"
        >
          <span>Kích hoạt dùng thử</span>
        </button>
      </div>

      <!-- Pro plan card -->
      <div class="relative bg-gradient-to-b from-violet-950/20 to-slate-950/60 border border-violet-500/30 rounded-xl p-6 flex flex-col justify-between hover:border-violet-500/50 transition-all shadow-lg shadow-violet-500/5 relative overflow-hidden group">
        <!-- Recommended badge -->
        <span class="absolute top-0 right-0 bg-violet-600 text-white font-bold text-[10px] px-3 py-1 rounded-bl-lg uppercase tracking-wider shadow">Phổ biến</span>
        <div>
          <h4 class="text-lg font-bold text-white">Pro Plan</h4>
          <p class="text-xs text-violet-400 mt-1">Đầy đủ tính năng phân tích</p>
          <div class="mt-4 flex items-baseline text-white">
            <span class="text-3xl font-extrabold">$29</span>
            <span class="text-slate-500 ml-1 text-sm">/ tháng</span>
          </div>
          <ul class="mt-6 space-y-2.5 text-xs text-slate-300">
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Không giới hạn Data Sources</span>
            </li>
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Metabase deep-cloning độc lập</span>
            </li>
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Thêm thành viên không giới hạn</span>
            </li>
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-violet-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Hỗ trợ kỹ thuật 24/7 qua Live Chat</span>
            </li>
          </ul>
        </div>
        <button
          on:click={() => handleCheckout('pro')}
          disabled={loadingCheckout}
          class="mt-8 w-full bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white font-semibold py-2.5 rounded-lg text-sm transition-all cursor-pointer shadow-lg shadow-violet-500/10 hover:shadow-violet-500/20 flex items-center justify-center space-x-2 border border-violet-500/20"
        >
          <span>Đăng ký thanh toán</span>
        </button>
      </div>

      <!-- Enterprise card -->
      <div class="relative bg-slate-950/60 border border-slate-800 rounded-xl p-6 flex flex-col justify-between hover:border-slate-700 transition-all group">
        <div>
          <h4 class="text-lg font-bold text-white">Pay-As-You-Go</h4>
          <p class="text-xs text-slate-500 mt-1">Dành cho quy mô lớn</p>
          <div class="mt-4 flex items-baseline text-white">
            <span class="text-2xl font-extrabold">Enterprise</span>
          </div>
          <ul class="mt-6 space-y-2.5 text-xs text-slate-400">
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Billing dựa trên dung lượng SeaweedFS</span>
            </li>
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Iceberg Storage: $0.15/GB/tháng</span>
            </li>
            <li class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" /></svg>
              <span>Sử dụng dedicated Trino cluster</span>
            </li>
          </ul>
        </div>
        <button
          on:click={() => addToast('info', 'Liên hệ sale@dataflow.com để thiết lập Enterprise.')}
          class="mt-8 w-full bg-slate-900 hover:bg-slate-800 border border-slate-800 hover:border-slate-700 text-slate-300 font-semibold py-2.5 rounded-lg text-sm transition-all cursor-pointer flex items-center justify-center space-x-2"
        >
          <span>Liên hệ sales</span>
        </button>
      </div>
    </div>

    {#if simulatedAlert}
      <div class="p-4 bg-amber-500/10 border border-amber-500/20 text-amber-400 rounded-lg text-xs leading-relaxed flex items-start space-x-2 animate-pulse">
        <svg class="w-4 h-4 mt-0.5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
        </svg>
        <div>
          <strong>Chế độ Giả lập:</strong> Bạn đang chuyển hướng tới cổng giả lập. Hệ thống sẽ tự động kích hoạt webhook thanh toán thành công và cấp phát các tài nguyên (Schema Trino, Group Keycloak, Metabase Cloned Dashboard) ngay lập tức!
        </div>
      </div>
    {/if}
  </div>
</div>
