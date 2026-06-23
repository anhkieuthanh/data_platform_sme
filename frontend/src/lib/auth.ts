import Keycloak from 'keycloak-js';

const keycloakConfig = {
  url: 'http://localhost:8080',
  realm: 'data-platform',
  clientId: 'portal-client'
};

export const keycloak = new Keycloak(keycloakConfig);

export async function initAuth(): Promise<boolean> {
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
