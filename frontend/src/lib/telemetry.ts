import posthog from 'posthog-js';

// Get PostHog configuration from environment variables if present
const POSTHOG_KEY = import.meta.env.VITE_POSTHOG_KEY || '';
const POSTHOG_HOST = import.meta.env.VITE_POSTHOG_HOST || 'https://us.i.posthog.com';

let isInitialized = false;

export function initTelemetry() {
  if (POSTHOG_KEY) {
    try {
      posthog.init(POSTHOG_KEY, {
        api_host: POSTHOG_HOST,
        person_profiles: 'identified_only',
        loaded: (ph) => {
          isInitialized = true;
          console.log('%c[Telemetry] PostHog initialized successfully.', 'color: #10b981; font-weight: bold;');
        }
      });
    } catch (e) {
      console.error('[Telemetry] Failed to initialize PostHog', e);
    }
  } else {
    console.log('%c[Telemetry] Running in Mock Mode (No PostHog key found).', 'color: #f59e0b; font-weight: bold;');
  }
}

export function trackEvent(eventName: string, properties: Record<string, any> = {}) {
  // Always log to console with dynamic styling in development/demo mode
  const style = 'color: #a855f7; font-weight: bold; background-color: rgba(168, 85, 247, 0.1); px-1; py-0.5; rounded;';
  console.log(`%c[Telemetry] Event: "${eventName}"`, style, properties);

  if (POSTHOG_KEY) {
    try {
      posthog.capture(eventName, properties);
    } catch (e) {
      console.error(`[Telemetry] Failed to capture event "${eventName}"`, e);
    }
  }
}
