declare global {
  interface Window {
    $crisp: any[];
    CRISP_WEBSITE_ID: string;
  }
}

const DEFAULT_CRISP_WEBSITE_ID = '5d9ee1db-cf86-4554-8e10-9c29d0f3c559';
const CRISP_WEBSITE_ID = import.meta.env.VITE_CRISP_WEBSITE_ID || DEFAULT_CRISP_WEBSITE_ID;

export function loadCrisp(websiteId: string = CRISP_WEBSITE_ID): boolean {
  if (typeof window === 'undefined') return false;

  // If websiteId is empty, not set, or equals the placeholder, do not load Crisp
  if (!websiteId || websiteId === '5d9ee1db-cf86-4554-8e10-9c29d0f3c559') {
    console.log('%c[Crisp] Live Chat is disabled (Website ID is empty or placeholder).', 'color: #f59e0b; font-weight: bold;');
    return false;
  }

  if (window.$crisp) return true;

  window.$crisp = [];
  window.CRISP_WEBSITE_ID = websiteId;

  (function () {
    const d = document;
    const s = d.createElement('script');
    s.src = 'https://client.crisp.chat/l.js';
    s.async = true;
    d.getElementsByTagName('head')[0].appendChild(s);
    console.log('%c[Crisp] Live Chat initialized successfully.', 'color: #10b981; font-weight: bold;');
  })();

  return true;
}

export function setCrispUser(email: string, nickname: string, tenantId: string) {
  if (typeof window === 'undefined' || !window.$crisp) return;

  window.$crisp.push(['set', 'user:email', [email]]);
  window.$crisp.push(['set', 'user:nickname', [nickname]]);
  window.$crisp.push(['set', 'session:data', [[['tenant_id', tenantId]]]]);
  
  console.log(`[Crisp] Session metadata bounded: ${email}, nickname=${nickname}, tenant_id=${tenantId}`);
}

export function resetCrisp() {
  if (typeof window === 'undefined' || !window.$crisp) return;
  window.$crisp.push(['do', 'session:reset']);
  console.log('[Crisp] Chat session reset.');
}
