import { mount } from 'svelte'
import './app.css'
import App from './App.svelte'
import { initAuth } from './lib/auth'

async function startApp() {
  // Initialize Keycloak SSO login flow. If offline, boots standard demo dashboard.
  await initAuth();
  
  const app = mount(App, {
    target: document.getElementById('app')!,
  })
  
  return app;
}

const app = startApp();
export default app;
