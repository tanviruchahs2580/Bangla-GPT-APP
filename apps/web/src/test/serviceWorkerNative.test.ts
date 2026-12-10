import { afterEach, describe, expect, it, vi } from "vitest";
import { Capacitor } from "@capacitor/core";
import {
  healNativeServiceWorker,
  shouldRegisterServiceWorker,
} from "../lib/serviceWorkerUpdate";

// Native shells must never register the PWA worker: `sw.js` is byte-identical
// across builds (vc236/vc238 share the bgpt-v4 worker), so an in-place APK
// update cannot refresh it, and a WebView holding the previous shell can keep
// serving it. These tests pin the guard and the native healing path without a
// device (no adb/JDK on this machine).
afterEach(() => {
  vi.restoreAllMocks();
  delete (navigator as unknown as { serviceWorker?: unknown }).serviceWorker;
  delete (window as unknown as { caches?: unknown }).caches;
});

describe("shouldRegisterServiceWorker", () => {
  it("registers on a production browser that supports service workers", () => {
    expect(
      shouldRegisterServiceWorker({
        isProd: true,
        isNative: false,
        hasServiceWorker: true,
      }),
    ).toBe(true);
  });

  it("never registers inside a native shell, even in production", () => {
    expect(
      shouldRegisterServiceWorker({
        isProd: true,
        isNative: true,
        hasServiceWorker: true,
      }),
    ).toBe(false);
  });

  it("stays off in dev builds and where the browser has no support", () => {
    expect(
      shouldRegisterServiceWorker({
        isProd: false,
        isNative: false,
        hasServiceWorker: true,
      }),
    ).toBe(false);
    expect(
      shouldRegisterServiceWorker({
        isProd: true,
        isNative: false,
        hasServiceWorker: false,
      }),
    ).toBe(false);
  });
});

describe("healNativeServiceWorker", () => {
  it("unregisters every worker and drops only this app's caches", async () => {
    vi.spyOn(Capacitor, "isNativePlatform").mockReturnValue(true);
    const unregisterA = vi.fn().mockResolvedValue(true);
    const unregisterB = vi.fn().mockResolvedValue(true);
    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: {
        getRegistrations: vi
          .fn()
          .mockResolvedValue([
            { unregister: unregisterA },
            { unregister: unregisterB },
          ]),
      },
    });
    const del = vi
      .fn<(key: string) => Promise<boolean>>()
      .mockResolvedValue(true);
    Object.defineProperty(window, "caches", {
      configurable: true,
      value: {
        keys: vi
          .fn()
          .mockResolvedValue(["bgpt-v4", "bgpt-fonts", "another-app"]),
        delete: del,
      },
    });

    await healNativeServiceWorker();

    expect(unregisterA).toHaveBeenCalledTimes(1);
    expect(unregisterB).toHaveBeenCalledTimes(1);
    // The bgpt- namespace only: another origin's/app's cache is not ours to
    // delete, and a wrong delete would take unrelated data with it.
    expect(del.mock.calls.map(([key]) => key)).toEqual([
      "bgpt-v4",
      "bgpt-fonts",
    ]);
  });

  it("is a no-op on the web", async () => {
    vi.spyOn(Capacitor, "isNativePlatform").mockReturnValue(false);
    const getRegistrations = vi.fn();
    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: { getRegistrations },
    });

    await healNativeServiceWorker();

    expect(getRegistrations).not.toHaveBeenCalled();
  });

  it("never lets a storage failure reject boot", async () => {
    vi.spyOn(Capacitor, "isNativePlatform").mockReturnValue(true);
    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: {
        getRegistrations: vi.fn().mockRejectedValue(new Error("bridge gone")),
      },
    });

    await expect(healNativeServiceWorker()).resolves.toBeUndefined();
  });
});
