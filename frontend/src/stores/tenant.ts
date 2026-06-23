import { writable } from 'svelte/store';
import { keycloak, authenticatedFetch } from '../lib/auth';

export interface Tenant {
  id: string;
  name: string;
  plan?: string;
  status?: string;
}

export const tenantsStore = writable<Tenant[]>([
  { id: 'default', name: 'SME Default Corp' }
]);

export const activeTenant = writable<Tenant>({ id: 'default', name: 'SME Default Corp' });

export async function initializeTenantsFromAuth() {
  const tokenParsed = keycloak.tokenParsed;
  if (!tokenParsed) {
    console.log('[Tenant Store] No token parsed, using default tenant');
    return;
  }

  const email = tokenParsed.email || tokenParsed.preferred_username;
  if (!email) return;

  try {
    const res = await authenticatedFetch(`http://localhost:8000/api/billing/workspace-status?email=${encodeURIComponent(email)}`);
    if (res.ok) {
      const dbWorkspaces = await res.json();
      if (dbWorkspaces && dbWorkspaces.length > 0) {
        const userTenants: Tenant[] = dbWorkspaces.map((ws: any) => ({
          id: ws.id,
          name: ws.name,
          plan: ws.plan,
          status: ws.status
        }));
        tenantsStore.set(userTenants);
        
        // Auto-select first active workspace
        const active = userTenants.find(t => t.status === 'active') || userTenants[0];
        activeTenant.set(active);
        console.log('[Tenant Store] Loaded tenants from DB:', userTenants);
        return;
      } else {
        // API succeeded but returned 0 workspaces
        tenantsStore.set([]);
        activeTenant.set({ id: 'unprovisioned', name: 'No Active Workspace' });
        console.log('[Tenant Store] Succeeded to load tenants but 0 workspaces found.');
        return;
      }
    }
  } catch (e) {
    console.error('[Tenant Store] Failed to fetch workspace status from DB:', e);
  }

  // Fallback: Parse groups from JWT directly if API is offline
  const groups: string[] = (tokenParsed as any).groups || [];
  const parsedTenants: Tenant[] = [];
  for (const group of groups) {
    const cleanGroup = group.replace(/^\//, '');
    if (cleanGroup.startsWith('tenant_')) {
      parsedTenants.push({
        id: cleanGroup,
        name: cleanGroup.replace('tenant_', 'Workspace ').toUpperCase()
      });
    }
  }

  if (parsedTenants.length > 0) {
    tenantsStore.set(parsedTenants);
    activeTenant.set(parsedTenants[0]);
  } else {
    // No workspace yet -> set special 'unprovisioned' state so UI displays pricing
    activeTenant.set({ id: 'unprovisioned', name: 'No Active Workspace' });
  }
}
