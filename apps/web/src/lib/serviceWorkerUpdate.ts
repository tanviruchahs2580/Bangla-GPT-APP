/**
 * PWA-02: service-worker update lifecycle.
 *
 * `sw.js` deliberately does not `skipWaiting` on an update over a live
 * session: taking control immediately would serve a new index.html that
 * references hashed chunks the open page never loaded. The user is told the
 * update is ready (the banner subscribes below) and only an explicit accept
 * hands over: the waiting worker gets SKIP_WAITING, and the page reloads once
 * `controllerchange` confirms the new worker controls it.
 */

import { Capacitor } from "@capacitor/core";

type Listener = (waiting: boolean) => void;

let registration: ServiceWorkerRegistration | null = null;
let waiting = false;
/** Only an accepted update may reload the page; clients.claim() on a first
 * install also fires controllerchange and must not cause a surprise reload. */
let accepted = false;
const listeners = new Set<Listener>();

function notify(): void {
  listeners.forEach((fn) => fn(waiting));
}

/** Subscribe to the waiting-update state; returns the unsubscribe function. */
export function subscribeUpdate(fn: Listener): () => void {
  listeners.add(fn);
  fn(waiting);
  return () => {
    listeners.delete(fn);
  };
}

export function updateWaiting(): boolean {
  return waiting;
}

/**
 * Register `/sw.js` (production builds only — callers gate on import.meta.env.
 * PROD) and start watching for an update over a live session.
 */
export async function registerServiceWorker(): Promise<void> {
  const reg = await navigator.serviceWorker.register("/sw.js");
  registration = reg;

  const markWaiting = (): void => {
    // No controller yet means a first install: the worker claims the page and
    // there is nothing for the user to accept.
    if (!navigator.serviceWorker.controller) return;
    waiting = true;
    notify();
  };

  if (reg.waiting) markWaiting();

  reg.addEventListener("updatefound", () => {
    const installing = reg.installing;
    if (!installing) return;
    installing.addEventListener("statechange", () => {
      if (installing.state === "installed") markWaiting();
    });
  });

  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (accepted) window.location.reload();
  });
}

/** Accept the waiting update: hand over, then reload onto the new shell. */
export function applyUpdate(): void {
  accepted = true;
  const pending = registration?.waiting;
  if (pending) {
    pending.postMessage({ type: "SKIP_WAITING" });
    return;
  }
  // Nothing waiting (e.g. a stale banner): a plain reload is still the way to
  // pick up whatever the server now serves.
  window.location.reload();
}

/**
 * Whether this surface should register the offline worker.
 *
 * Native shells are excluded on purpose: they bundle the web assets and
 * replace them with the APK, so a worker adds no offline capability the shell
 * does not already have — it only adds a cache that can outlive the update.
 * `sw.js` is byte-identical across builds (vc236 and vc238 share the same
 * `bgpt-v4` worker), so an in-place APK update never refreshes the worker and
 * a WebView holding the previous shell can keep serving it. The PWA keeps the
 * worker; the APK must not.
 */
export function shouldRegisterServiceWorker(flags: {
  isProd: boolean;
  isNative: boolean;
  hasServiceWorker: boolean;
}): boolean {
  return flags.isProd && flags.hasServiceWorker && !flags.isNative;
}

/**
 * Native-only repair for installs that registered the PWA worker before the
 * guard existed. Unregisters every worker and drops this app's caches (the
 * `bgpt-` namespace only — never another origin's data), so the WebView falls
 * back to the assets bundled in the current APK.
 *
 * Best-effort by contract: a bridge or storage failure must not block boot,
 * and the bundled shell loads fine without a worker.
 */
export async function healNativeServiceWorker(): Promise<void> {
  if (!Capacitor.isNativePlatform()) return;
  if (!("serviceWorker" in navigator)) return;
  try {
    const regs = await navigator.serviceWorker.getRegistrations();
    await Promise.all(regs.map((reg) => reg.unregister()));
    if ("caches" in window) {
      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter((key) => key.startsWith("bgpt-"))
          .map((key) => caches.delete(key)),
      );
    }
  } catch {
    /* best-effort: the bundled shell still loads without a worker */
  }
}

/**
 * Boot wiring. On native, heal instead of registering; on the web, register
 * on load exactly as before (and only in production — in dev the cache-first
 * strategy would serve stale Vite modules and break HMR).
 */
export function initServiceWorker(): void {
  if (Capacitor.isNativePlatform()) {
    void healNativeServiceWorker();
    return;
  }
  if (
    !shouldRegisterServiceWorker({
      isProd: import.meta.env.PROD,
      isNative: false,
      hasServiceWorker: "serviceWorker" in navigator,
    })
  ) {
    return;
  }
  window.addEventListener("load", () => {
    registerServiceWorker().catch(() => {
      /* offline support is best-effort; never block the app on SW errors */
    });
  });
}
