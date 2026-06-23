<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { activeTenant } from '../stores/tenant';
  import { addToast } from '../stores/toast';
  import { trackEvent } from '../lib/telemetry';
  import { authenticatedFetch } from '../lib/auth';

  export let isOpen = false;

  let rating = 5;
  let hoverRating = 0;
  let comment = '';
  let email = 'demo@sme-corp.com';
  let submitting = false;

  const dispatch = createEventDispatcher();

  async function handleSubmit() {
    if (!comment.trim()) {
      addToast('error', 'Vui lòng nhập nội dung bình luận phản hồi.');
      return;
    }

    submitting = true;
    trackEvent('feedback_submission_started', { rating, email });

    try {
      const response = await authenticatedFetch('http://localhost:8000/api/connections/feedback', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Tenant-ID': $activeTenant.id
        },
        body: JSON.stringify({
          rating,
          comment,
          user_email: email
        })
      });

      if (response.ok) {
        addToast('success', 'Cảm ơn phản hồi của bạn! Đội ngũ Product sẽ rà soát và phản hồi sớm nhất.');
        trackEvent('feedback_submission_success', { rating, email });
        // Reset and close
        comment = '';
        rating = 5;
        isOpen = false;
      } else {
        const errData = await response.json();
        addToast('error', errData.detail || 'Không thể gửi phản hồi lúc này.');
        trackEvent('feedback_submission_failed', { error: errData.detail });
      }
    } catch (e: any) {
      addToast('error', e.message || 'Lỗi kết nối đến máy chủ.');
      trackEvent('feedback_submission_failed', { error: e.message });
    } finally {
      submitting = false;
    }
  }

  function handleClose() {
    isOpen = false;
    trackEvent('feedback_modal_closed');
  }
</script>

{#if isOpen}
  <!-- Overlay Backdrop -->
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4">
    <button 
      on:click={handleClose} 
      class="fixed inset-0 bg-[#04050a]/70 backdrop-blur-sm cursor-default"
      aria-label="Đóng phản hồi"
    ></button>

    <!-- Glassmorphic Card Dialog -->
    <div class="w-full max-w-md bg-slate-900/90 border border-slate-800 backdrop-blur-md rounded-2xl p-6 shadow-2xl shadow-violet-500/10 z-10 space-y-5 animate-fade-in relative">
      
      <!-- Top header -->
      <div class="flex items-center justify-between pb-3 border-b border-slate-800/60">
        <div class="flex items-center space-x-2">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-5 h-5 text-violet-400">
            <path stroke-linecap="round" stroke-linejoin="round" d="M8.625 12a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H8.25m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H12m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0h-.375M21 12c0 4.556-4.03 8.25-9 8.25a9.764 9.764 0 01-2.555-.337A5.972 5.972 0 015.41 18.09a5.967 5.967 0 01-.707-3.538 5.977 5.977 0 011.511-4.061A9.764 9.764 0 0012 3.75c4.97 0 9 3.694 9 8.25z" />
          </svg>
          <h3 class="text-base font-bold text-slate-100">Gửi phản hồi cho Product Team</h3>
        </div>
        <button
          on:click={handleClose}
          class="text-slate-500 hover:text-slate-300 transition-colors"
          title="Đóng"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <!-- Rating Selection -->
      <div class="space-y-2">
        <span class="block text-xs font-semibold text-slate-400 uppercase tracking-wider">Đánh giá hệ thống</span>
        <div class="flex items-center space-x-1.5 py-1">
          {#each [1, 2, 3, 4, 5] as star}
            <button
              type="button"
              on:click={() => rating = star}
              on:mouseenter={() => hoverRating = star}
              on:mouseleave={() => hoverRating = 0}
              class="text-2xl transition-transform duration-100 hover:scale-125 focus:outline-none cursor-pointer"
            >
              {#if hoverRating ? star <= hoverRating : star <= rating}
                <span class="text-amber-400">★</span>
              {:else}
                <span class="text-slate-700">★</span>
              {/if}
            </button>
          {/each}
          <span class="text-xs text-slate-400 ml-2 font-medium">
            {#if (hoverRating || rating) === 5}Rất hài lòng 😍
            {:else if (hoverRating || rating) === 4}Hài lòng 🙂
            {:else if (hoverRating || rating) === 3}Bình thường 😐
            {:else if (hoverRating || rating) === 2}Chưa tốt 🙁
            {:else}Rất tệ 😡{/if}
          </span>
        </div>
      </div>

      <!-- Contact Email -->
      <div class="space-y-2">
        <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider" for="emailInput">Email liên hệ</label>
        <input
          id="emailInput"
          type="email"
          bind:value={email}
          placeholder="email@doanhnghiep.com"
          disabled={submitting}
          class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50"
        />
      </div>

      <!-- Comment Text -->
      <div class="space-y-2">
        <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider" for="commentInput">Ý kiến đóng góp / Báo lỗi</label>
        <textarea
          id="commentInput"
          bind:value={comment}
          rows="4"
          placeholder="Hãy mô tả khó khăn bạn gặp phải hoặc gợi ý cải tiến..."
          disabled={submitting}
          class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-violet-500 disabled:opacity-50 resize-none"
        ></textarea>
      </div>

      <!-- Footer Buttons -->
      <div class="flex items-center justify-end space-x-3 pt-3 border-t border-slate-800/60">
        <button
          type="button"
          on:click={handleClose}
          disabled={submitting}
          class="px-4 py-2 rounded-lg text-xs font-semibold text-slate-400 hover:text-slate-100 hover:bg-slate-800/40 transition-colors disabled:opacity-50"
        >
          Hủy bỏ
        </button>
        <button
          type="button"
          on:click={handleSubmit}
          disabled={submitting}
          class="px-5 py-2 rounded-lg text-xs font-semibold text-white bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 shadow-md shadow-violet-500/10 transition-all duration-200 flex items-center space-x-2 disabled:opacity-50"
        >
          {#if submitting}
            <svg class="animate-spin h-3 w-3 text-white" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <span>Đang gửi...</span>
          {:else}
            <span>Gửi phản hồi</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
