<script lang="ts">
  import { onMount, onDestroy, tick } from 'svelte';
  import { trackEvent } from '../lib/telemetry';

  export let activeTab: string;
  export let isOpen = false;

  interface Step {
    target: string;
    title: string;
    description: string;
    position: 'top' | 'bottom' | 'left' | 'right';
    tab?: string;
  }

  const steps: Step[] = [
    {
      target: '[data-tour="sidebar-brand"]',
      title: 'Chào mừng đến với DataFlow',
      description: 'Nền tảng hồ dữ liệu (Lakehouse) đa tenant được thiết kế tối ưu cho doanh nghiệp vừa và nhỏ.',
      position: 'right'
    },
    {
      target: '[data-tour="sidebar-nav"]',
      title: 'Thanh điều hướng',
      description: 'Chuyển đổi giữa các phân hệ: Wizard cấu hình, Giám sát hệ thống (System Monitor), Không gian phân tích (Analytics), và Quản trị người dùng.',
      position: 'right'
    },
    {
      target: '[data-tour="header-tenant"]',
      title: 'Lựa chọn Tenant',
      description: 'Hệ thống cô lập hoàn toàn dữ liệu giữa các khách hàng (Tenant). Bạn có thể dễ dàng chuyển đổi tenant tại đây để xem môi trường tương ứng.',
      position: 'bottom'
    },
    {
      target: '[data-tour="db-form"]',
      title: 'Cấu hình Nguồn Dữ Liệu',
      description: 'Nhập thông tin kết nối tới cơ sở dữ liệu nguồn của bạn (hỗ trợ PostgreSQL, MySQL) để chuẩn bị đồng bộ.',
      position: 'right',
      tab: 'wizard'
    },
    {
      target: '[data-tour="test-btn"]',
      title: 'Kiểm tra Kết Nối',
      description: 'Bấm nút này để xác thực thông tin kết nối và tự động khám phá cấu trúc bảng (Schema Discovery).',
      position: 'top',
      tab: 'wizard'
    },
    {
      target: '[data-tour="tables-card"]',
      title: 'Đồng Bộ Hồ Dữ Liệu',
      description: 'Xem danh sách bảng dữ liệu được phát hiện, chọn bảng cần đồng bộ và nhấn nút bắt đầu đưa dữ liệu vào Lakehouse.',
      position: 'left',
      tab: 'wizard'
    }
  ];

  let currentStep = 0;
  let targetEl: HTMLElement | null = null;
  let tooltipEl: HTMLElement | null = null;
  let rect: DOMRect | null = null;
  let tooltipStyle = 'opacity: 0;';

  $: if (isOpen) {
    initTour();
  }

  $: if (isOpen && currentStep >= 0 && currentStep < steps.length) {
    const step = steps[currentStep];
    if (step.tab && activeTab !== step.tab) {
      activeTab = step.tab;
    }
    trackEvent('onboarding_step_viewed', {
      step_index: currentStep + 1,
      title: step.title,
      target: step.target
    });
    // Give DOM a tick to update in case tab switched or element rendered
    tick().then(findAndPosition);
  }

  function initTour() {
    // Read from localStorage if already completed
    const completed = localStorage.getItem('dataflow_onboarding_completed');
    // If opening manually, we ignore completed flag
    currentStep = 0;
    trackEvent('onboarding_started');
    findAndPosition();
  }

  async function findAndPosition() {
    if (!isOpen) return;
    
    // Retry finding element a few times if tab switch is lazy
    let retries = 5;
    const step = steps[currentStep];
    
    while (retries > 0) {
      targetEl = document.querySelector(step.target) as HTMLElement;
      if (targetEl) break;
      await new Promise(resolve => setTimeout(resolve, 50));
      retries--;
    }

    if (!targetEl) {
      console.warn(`Target element not found: ${step.target}`);
      rect = null;
      // Default to center if element is missing
      tooltipStyle = `
        position: fixed;
        left: 50%;
        top: 50%;
        transform: translate(-50%, -50%);
        opacity: 1;
      `;
      return;
    }

    // Target found, scroll into view if needed
    targetEl.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    
    // Recalculate
    await tick();
    rect = targetEl.getBoundingClientRect();
    
    // Now position tooltip
    await tick();
    if (!tooltipEl) return;
    
    const tWidth = tooltipEl.offsetWidth || 320;
    const tHeight = tooltipEl.offsetHeight || 180;
    const pos = step.position;
    const gap = 16;
    
    let top = 0;
    let left = 0;
    
    if (pos === 'right') {
      left = rect.right + gap;
      top = rect.top + (rect.height - tHeight) / 2;
    } else if (pos === 'left') {
      left = rect.left - gap - tWidth;
      top = rect.top + (rect.height - tHeight) / 2;
    } else if (pos === 'top') {
      left = rect.left + (rect.width - tWidth) / 2;
      top = rect.top - gap - tHeight;
    } else { // bottom
      left = rect.left + (rect.width - tWidth) / 2;
      top = rect.bottom + gap;
    }
    
    // Constrain to viewport boundaries
    const margin = 16;
    if (left < margin) {
      left = margin;
    } else if (left + tWidth > window.innerWidth - margin) {
      left = window.innerWidth - tWidth - margin;
    }
    
    if (top < margin) {
      top = margin;
    } else if (top + tHeight > window.innerHeight - margin) {
      top = window.innerHeight - tHeight - margin;
    }
    
    tooltipStyle = `
      position: fixed;
      left: ${left}px;
      top: ${top}px;
      opacity: 1;
      transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    `;
  }

  function handleNext() {
    if (currentStep < steps.length - 1) {
      currentStep++;
    } else {
      completeTour();
    }
  }

  function handleBack() {
    if (currentStep > 0) {
      currentStep--;
    }
  }

  function completeTour() {
    isOpen = false;
    localStorage.setItem('dataflow_onboarding_completed', 'true');
    if (currentStep === steps.length - 1) {
      trackEvent('onboarding_completed');
    } else {
      trackEvent('onboarding_skipped', { last_step: currentStep + 1 });
    }
  }

  // Setup dynamic updates on scroll or resize
  function handleResizeScroll() {
    if (isOpen) {
      findAndPosition();
    }
  }

  onMount(() => {
    // If not completed previously, auto trigger
    const completed = localStorage.getItem('dataflow_onboarding_completed');
    if (!completed) {
      // Auto open after a small delay
      setTimeout(() => {
        isOpen = true;
      }, 800);
    }
    window.addEventListener('resize', handleResizeScroll);
    window.addEventListener('scroll', handleResizeScroll, true);
  });

  onDestroy(() => {
    if (typeof window !== 'undefined') {
      window.removeEventListener('resize', handleResizeScroll);
      window.removeEventListener('scroll', handleResizeScroll, true);
    }
  });
</script>

{#if isOpen}
  <!-- Backdrop Masking Overlay -->
  <div class="fixed inset-0 z-50 pointer-events-none">
    <svg class="absolute inset-0 w-full h-full pointer-events-auto">
      <defs>
        <mask id="tour-mask">
          <rect x="0" y="0" width="100%" height="100%" fill="white" />
          {#if rect}
            <rect
              x={rect.left - 8}
              y={rect.top - 8}
              width={rect.width + 16}
              height={rect.height + 16}
              rx="12"
              fill="black"
            />
          {/if}
        </mask>
      </defs>
      <!-- Overlay backdrop that is cut out at the target element location -->
      <rect
        x="0"
        y="0"
        width="100%"
        height="100%"
        fill="rgba(4, 5, 10, 0.7)"
        class="backdrop-blur-[1px] transition-all duration-300"
        mask="url(#tour-mask)"
        on:click={completeTour}
        role="button"
        tabindex="-1"
        aria-label="Đóng hướng dẫn"
        on:keydown={(e) => { if (e.key === 'Escape') completeTour(); }}
      />
    </svg>

    <!-- Glassmorphic Tooltip Card -->
    <div
      bind:this={tooltipEl}
      style={tooltipStyle}
      class="w-[320px] bg-slate-900/90 border border-slate-800 backdrop-blur-md rounded-2xl p-5 shadow-2xl shadow-violet-500/10 pointer-events-auto z-50 relative"
    >
      <!-- Small Directional Arrow -->
      {#if rect && steps[currentStep]}
        {#if steps[currentStep].position === 'bottom'}
          <div class="w-3 h-3 absolute bg-slate-900 border-t border-l border-slate-800 top-0 left-1/2 -translate-x-1/2 -translate-y-1/2 rotate-45"></div>
        {:else if steps[currentStep].position === 'top'}
          <div class="w-3 h-3 absolute bg-slate-900 border-b border-r border-slate-800 bottom-0 left-1/2 -translate-x-1/2 translate-y-1/2 rotate-45"></div>
        {:else if steps[currentStep].position === 'left'}
          <div class="w-3 h-3 absolute bg-slate-900 border-t border-r border-slate-800 right-0 top-1/2 translate-x-1/2 -translate-y-1/2 rotate-45"></div>
        {:else if steps[currentStep].position === 'right'}
          <div class="w-3 h-3 absolute bg-slate-900 border-b border-l border-slate-800 left-0 top-1/2 -translate-x-1/2 -translate-y-1/2 rotate-45"></div>
        {/if}
      {/if}

      <!-- Header / Progress -->
      <div class="flex items-center justify-between mb-3">
        <span class="text-xs font-semibold uppercase tracking-wider text-violet-400">
          Hướng dẫn • {currentStep + 1}/{steps.length}
        </span>
        <button
          on:click={completeTour}
          class="text-slate-500 hover:text-slate-300 transition-colors"
          title="Bỏ qua hướng dẫn"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <!-- Title & Description -->
      <div class="space-y-1.5 mb-5">
        <h4 class="text-sm font-bold text-slate-100 leading-snug">
          {steps[currentStep]?.title}
        </h4>
        <p class="text-xs text-slate-400 leading-relaxed">
          {steps[currentStep]?.description}
        </p>
      </div>

      <!-- Footer Buttons & Progress Dots -->
      <div class="flex items-center justify-between pt-3 border-t border-slate-800/60">
        <!-- Progress Dots -->
        <div class="flex space-x-1">
          {#each steps as _, i}
            <div
              class="h-1.5 rounded-full transition-all duration-300 {i === currentStep ? 'w-4 bg-violet-500' : 'w-1.5 bg-slate-700'}"
            ></div>
          {/each}
        </div>

        <!-- Navigation buttons -->
        <div class="flex space-x-2">
          {#if currentStep > 0}
            <button
              on:click={handleBack}
              class="px-2.5 py-1.5 rounded-lg text-xs font-semibold text-slate-400 hover:text-slate-100 hover:bg-slate-800/40 transition-colors"
            >
              Quay lại
            </button>
          {/if}
          
          <button
            on:click={handleNext}
            class="px-3.5 py-1.5 rounded-lg text-xs font-semibold text-white bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 shadow-md shadow-violet-500/10 transition-all duration-200"
          >
            {currentStep === steps.length - 1 ? 'Hoàn thành' : 'Tiếp tục'}
          </button>
        </div>
      </div>
    </div>
  </div>
{/if}
