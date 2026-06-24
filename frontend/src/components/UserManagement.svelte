<script lang="ts">
  import { onMount } from 'svelte';
  import { activeTenant } from '../stores/tenant';

  // Mock directories separated by Tenant ID
  let tenantUsers: Record<string, any[]> = {
    tenant_a: [
      { id: 'a1', name: 'Nguyen Van A (Corp A)', email: 'a@corpa.com', role: 'Admin', status: 'Active' },
      { id: 'a2', name: 'Tran Thi B (Corp A)', email: 'b@corpa.com', role: 'Analyst', status: 'Active' },
      { id: 'a3', name: 'Le Van C (Corp A)', email: 'c@corpa.com', role: 'Viewer', status: 'Active' },
    ],
    tenant_b: [
      { id: 'b1', name: 'Pham Minh D (Corp B)', email: 'd@corpb.com', role: 'Admin', status: 'Active' },
      { id: 'b2', name: 'Hoang Lan E (Corp B)', email: 'e@corpb.com', role: 'Analyst', status: 'Active' },
    ],
    default: [
      { id: 'd1', name: 'System Administrator', email: 'admin@lakehouse.internal', role: 'Admin', status: 'Active' },
    ]
  };

  onMount(() => {
    const saved = localStorage.getItem('tenant_users');
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        // Ensure default system administrator (id: 'd1') exists in all tenant arrays
        const defaultAdmin = tenantUsers['default'].find(u => u.id === 'd1');
        if (defaultAdmin) {
          for (const tid in parsed) {
            if (Array.isArray(parsed[tid]) && !parsed[tid].some(u => u.id === 'd1')) {
              parsed[tid] = [defaultAdmin, ...parsed[tid]];
            }
          }
        }
        tenantUsers = parsed;
        saveUsers();
      } catch (e) {
        console.error('Failed to parse tenant_users from localStorage', e);
      }
    } else {
      saveUsers();
    }
  });

  function saveUsers() {
    localStorage.setItem('tenant_users', JSON.stringify(tenantUsers));
  }

  // Derive user list reactively based on selected tenant
  let users: any[] = [];
  $: {
    const tid = $activeTenant.id;
    users = tenantUsers[tid] || tenantUsers['default'];
  }

  let newName = '';
  let newEmail = '';
  let newRole = 'Viewer';
  let openAddModal = false;

  function addUser() {
    if (newName && newEmail) {
      const tid = $activeTenant.id;
      const newUsr = {
        id: Math.random().toString(36).substring(7),
        name: newName,
        email: newEmail,
        role: newRole,
        status: 'Active'
      };
      
      // Update tenant-specific array
      if (!tenantUsers[tid]) {
        tenantUsers[tid] = [...(tenantUsers['default'] || [])];
      }
      tenantUsers[tid] = [...tenantUsers[tid], newUsr];
      tenantUsers = tenantUsers; // Trigger Svelte reactivity
      saveUsers();
      
      newName = '';
      newEmail = '';
      newRole = 'Viewer';
      openAddModal = false;
    }
  }

  function deleteUser(id: string) {
    const tid = $activeTenant.id;
    tenantUsers[tid] = tenantUsers[tid].filter(u => u.id !== id);
    tenantUsers = tenantUsers; // Trigger Svelte reactivity
    saveUsers();
  }
</script>

<div class="space-y-8 max-w-5xl mx-auto p-4 animate-fade-in">
  <!-- Title section -->
  <div class="flex items-center justify-between">
    <div>
      <h2 class="text-2xl font-bold text-slate-100">User Management</h2>
      <p class="text-sm text-slate-400">Manage member access and assign data security roles within your workspace.</p>
    </div>
    <button
      on:click={() => openAddModal = true}
      class="px-4 py-2.5 rounded-lg bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white font-semibold text-sm transition-all duration-200 flex items-center space-x-2 shadow-lg shadow-violet-500/20 active:scale-95"
    >
      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="w-4 h-4">
        <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
      </svg>
      <span>Invite User</span>
    </button>
  </div>

  <!-- Users Table Card -->
  <div class="bg-slate-900/40 rounded-2xl border border-slate-800 backdrop-blur-sm overflow-hidden shadow-xl animate-slide-up">
    <div class="px-6 py-4 border-b border-slate-850 flex items-center justify-between">
      <h3 class="text-base font-semibold text-slate-200">Current Members ({$activeTenant.name})</h3>
    </div>
    
    <div class="overflow-x-auto">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b border-slate-850 text-xs font-bold text-slate-500 uppercase tracking-wider bg-slate-950/20">
            <th class="px-6 py-4">Name</th>
            <th class="px-6 py-4">Email</th>
            <th class="px-6 py-4">Role</th>
            <th class="px-6 py-4">Status</th>
            <th class="px-6 py-4 text-right">Actions</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-850 text-sm">
          {#each users as user}
            <tr class="hover:bg-slate-800/10 transition-colors">
              <td class="px-6 py-4 font-semibold text-slate-200">{user.name}</td>
              <td class="px-6 py-4 text-slate-400 font-mono">{user.email}</td>
              <td class="px-6 py-4">
                <select
                  value={user.role}
                  on:change={(e) => {
                    const newRoleVal = e.currentTarget.value;
                    const tid = $activeTenant.id;
                    const idx = tenantUsers[tid].findIndex(u => u.id === user.id);
                    if (idx !== -1) {
                      tenantUsers[tid][idx].role = newRoleVal;
                      tenantUsers[tid] = [...tenantUsers[tid]];
                      tenantUsers = tenantUsers; // Trigger Svelte reactivity
                      saveUsers();
                    }
                  }}
                  class="bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs font-semibold focus:outline-none focus:border-violet-500 cursor-pointer
                    {user.role === 'Admin' ? 'text-rose-400 border-rose-500/20' : ''}
                    {user.role === 'Analyst' ? 'text-violet-400 border-violet-500/20' : ''}
                    {user.role === 'Viewer' ? 'text-slate-400 border-slate-700/55' : ''}"
                >
                  <option value="Viewer">Viewer</option>
                  <option value="Analyst">Analyst</option>
                  <option value="Admin">Admin</option>
                </select>
              </td>
              <td class="px-6 py-4">
                <span class="inline-flex items-center space-x-1.5 text-emerald-400 text-xs font-semibold">
                  <span class="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                  <span>{user.status}</span>
                </span>
              </td>
              <td class="px-6 py-4 text-right">
                {#if user.role !== 'Admin'}
                  <button
                    on:click={() => deleteUser(user.id)}
                    class="text-xs text-rose-400 hover:text-rose-300 font-semibold px-2 py-1 transition-colors"
                  >
                    Revoke Access
                  </button>
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  </div>

  <!-- Add User Modal Dialog -->
  {#if openAddModal}
    <div class="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-6 w-full max-w-md space-y-6 shadow-2xl animate-in fade-in zoom-in duration-200">
        <div>
          <h3 class="text-lg font-bold text-slate-100">Invite Workspace Member</h3>
          <p class="text-xs text-slate-400">Invite a new user to **{$activeTenant.name}** Keycloak directory group.</p>
        </div>

        <div class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="uName">Full Name</label>
            <input 
              id="uName"
              type="text" 
              bind:value={newName} 
              placeholder="e.g. Tran Van F" 
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500"
            />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="uEmail">Email Address</label>
            <input 
              id="uEmail"
              type="email" 
              bind:value={newEmail} 
              placeholder="e.g. f@example.com" 
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500"
            />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2" for="uRole">Role Access</label>
            <select 
              id="uRole"
              bind:value={newRole}
              class="w-full bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-violet-500"
            >
              <option value="Viewer">Viewer</option>
              <option value="Analyst">Analyst</option>
              <option value="Admin">Admin (Full Control)</option>
            </select>
          </div>
        </div>

        <div class="flex items-center justify-end space-x-3">
          <button
            on:click={() => openAddModal = false}
            class="px-4 py-2 rounded-lg bg-slate-950 hover:bg-slate-900 border border-slate-800 text-slate-400 text-sm font-semibold transition-colors"
          >
            Cancel
          </button>
          <button
            on:click={addUser}
            disabled={!newName || !newEmail}
            class="px-5 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-white text-sm font-semibold transition-all shadow-lg shadow-violet-500/20"
          >
            Send Invitation
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>
