/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE?: string;
  /** Commit the native bundle was built from (CI sets this for the APK). */
  readonly VITE_BUILD_COMMIT?: string;
  /** Play versionCode of the native bundle (CI sets this for the APK). */
  readonly VITE_BUILD_NUMBER?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

declare module "*.css?raw" {
  const content: string;
  export default content;
}

// vitest reads the stylesheet source for the print-CSS check
declare module "node:fs" {
  export function readFileSync(path: string, encoding: string): string;
}
