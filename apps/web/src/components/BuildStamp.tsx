import { Capacitor } from "@capacitor/core";

/**
 * Native-only build identity, printed in the app footer.
 *
 * The installed APK cannot be identified from Settings: every build so far
 * carries `versionName 0.15.0` and only the Play versionCode differs, which
 * Android does not show. A line like `build 239 · 9b3a700` makes "is this the
 * new UI?" answerable from the screen itself.
 *
 * Hidden on the web/PWA on purpose: the hosted build's identity is already
 * visible from its deployment, and a stamp that changes on every CI run would
 * only churn the visual snapshot matrix.
 */
export function buildLabel(commit?: string, number?: string): string | null {
  const sha = (commit ?? "").trim();
  const code = (number ?? "").trim();
  if (!sha && !code) return null;
  const short = sha ? sha.slice(0, 7) : "";
  if (code && short) return `build ${code} · ${short}`;
  if (code) return `build ${code}`;
  return `build ${short}`;
}

export default function BuildStamp() {
  if (!Capacitor.isNativePlatform()) return null;
  const label = buildLabel(
    import.meta.env.VITE_BUILD_COMMIT,
    import.meta.env.VITE_BUILD_NUMBER,
  );
  if (!label) return null;
  return (
    <div className="build-stamp" dir="ltr">
      {label}
    </div>
  );
}
