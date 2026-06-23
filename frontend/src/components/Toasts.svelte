<script lang="ts">
  import { toasts, dismissToast } from '../stores/toast';
  import { fly } from 'svelte/transition';
</script>

<div class="fixed top-6 right-6 z-[9999] flex flex-col gap-3 max-w-sm w-full pointer-events-none">
  {#each $toasts as toast (toast.id)}
    <div
      in:fly={{ y: -20, duration: 300 }}
      out:fly={{ x: 100, duration: 250 }}
      class="pointer-events-auto flex items-start gap-3 p-4 rounded-xl shadow-2xl border bg-slate-900/90 backdrop-blur-md border-slate-800/80 hover:border-slate-700/80 transition-colors duration-200"
      class:border-l-4={true}
      class:border-l-emerald-500={toast.type === 'success'}
      class:border-l-rose-500={toast.type === 'error'}
      class:border-l-amber-500={toast.type === 'warning'}
      class:border-l-sky-500={toast.type === 'info'}
    >
      <!-- Icon -->
      <div class="flex-shrink-0 mt-0.5">
        {#if toast.type === 'success'}
          <svg class="w-5 h-5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        {:else if toast.type === 'error'}
          <svg class="w-5 h-5 text-rose-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        {:else if toast.type === 'warning'}
          <svg class="w-5 h-5 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
        {:else}
          <svg class="w-5 h-5 text-sky-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        {/if}
      </div>

      <!-- Message -->
      <div class="flex-grow">
        <p class="text-sm font-medium text-slate-200 leading-relaxed pr-2">{toast.message}</p>
      </div>

      <!-- Close Button -->
      <button
        on:click={() => dismissToast(toast.id)}
        aria-label="Close"
        class="flex-shrink-0 text-slate-500 hover:text-slate-300 rounded-lg p-0.5 hover:bg-slate-800/40 transition-colors duration-150"
      >
        <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>
  {/each}
</div>
