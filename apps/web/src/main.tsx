import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import * as Sentry from "@sentry/react";
// Sentry — no-op when DSN absent
if (import.meta.env.VITE_SENTRY_DSN) {
  Sentry.init({
    dsn: import.meta.env.VITE_SENTRY_DSN as string,
    environment: import.meta.env.MODE,
    tracesSampleRate: 0.1,
  });
}
import "./styles.css";
// E5 Phase 2: self-hosted WOFF2 faces (public/fonts/, OFL-licensed) with a
// measured metric-matched fallback — replaces the @fontsource package CSS.
// The critical Bengali face is preloaded from index.html (stable /fonts/
// path, no build hash to go stale).
import "./fonts.css";
import { App, queryClient } from "./App";
import { AuthProvider } from "./AuthContext";
import { AppErrorBoundary } from "./components/AppErrorBoundary";
import { initInstallPrompt } from "./lib/installPrompt";
import { initLowData } from "./lib/lowData";
import { initNativeSystemUi } from "./lib/nativeSystemUi";
import { initServiceWorker } from "./lib/serviceWorkerUpdate";

// apply the persisted low-data mode before first paint.
initLowData();
initInstallPrompt();
// native-only, best-effort: syncs the status-bar icon style with the theme.
// Never awaited — a plugin failure must not delay first paint (see the module).
void initNativeSystemUi();
const rootElement = document.getElementById("root");
if (!rootElement) throw new Error("index.html is missing #root");
ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    {/* Last-resort boundary for errors above the routes (providers, shell);
        per-route recovery lives in RouteErrorBoundary (F-001). */}
    <AppErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </QueryClientProvider>
    </AppErrorBoundary>
  </React.StrictMode>,
);

// PWA: register the service worker in production browser builds only — in dev
// the cache-first strategy would serve stale Vite modules and break HMR. The
// native shells never register it: their assets ship inside the APK, and a
// worker left over from an earlier install can pin the previous shell (see the
// module). On native this heals such an install instead.
initServiceWorker();
