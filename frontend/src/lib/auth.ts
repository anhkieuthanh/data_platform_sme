import Keycloak from 'keycloak-js';

const keycloakConfig = {
  url: 'http://localhost:8080',
  realm: 'data-platform',
  clientId: 'portal-client'
};

export const keycloak = new Keycloak(keycloakConfig);

export async function initAuth(): Promise<boolean> {
  const isE2E = typeof window !== 'undefined' && 
    (localStorage.getItem('e2e_test') === 'true' || window.location.search.includes('e2e_test=true'));
  
  if (isE2E) {
    console.log('[Auth] Bypassing Keycloak auth for E2E testing.');
    if (window.location.search.includes('e2e_test=true')) {
      localStorage.setItem('e2e_test', 'true');
    }
    (keycloak as any).authenticated = true;
    (keycloak as any).token = 'mock-e2e-token';
    (keycloak as any).tokenParsed = {
      email: 'e2e-owner@test.com',
      preferred_username: 'e2e-owner',
      given_name: 'E2E',
      family_name: 'Owner',
      groups: []
    };
    return true;
  }

  try {
    const authenticated = await keycloak.init({
      onLoad: 'login-required',
      checkLoginIframe: false
    });
    console.log(`[Auth] Keycloak initialized. Authenticated: ${authenticated}`);
    return authenticated;
  } catch (error) {
    console.error('[Auth] Failed to initialize Keycloak:', error);
    // Return false, allowing the app to gracefully boot with mock fallback in offline dev mode
    return false;
  }
}

export async function getToken(): Promise<string | undefined> {
  if (typeof window !== 'undefined' && localStorage.getItem('e2e_test') === 'true') {
    return 'mock-e2e-token';
  }
  if (!keycloak.token) return undefined;
  
  try {
    // Refresh token if it expires in less than 30 seconds
    const refreshed = await keycloak.updateToken(30);
    if (refreshed) {
      console.log('[Auth] Token refreshed successfully');
    }
  } catch (error) {
    console.error('[Auth] Failed to refresh token, logging in again...', error);
    keycloak.login();
  }
  
  return keycloak.token;
}

export function logout() {
  if (typeof window !== 'undefined' && localStorage.getItem('e2e_test') === 'true') {
    localStorage.removeItem('e2e_test');
    window.location.href = window.location.origin;
    return;
  }
  keycloak.logout({ redirectUri: window.location.origin });
}

export async function authenticatedFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const token = await getToken();
  const headers = new Headers(init?.headers);
  
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  
  return fetch(input, {
    ...init,
    headers
  });
}
