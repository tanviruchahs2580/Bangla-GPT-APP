# Baseline — before any change (2026-12-07)

## Repository state

| Item | Value |
|---|---|
| Branch | `claude/intelligent-mayer-f9gnd5` (session branch, created from `main`) |
| Starting commit | `31e3e60` "Merge pull request #148 … chore/changelog-0.15.0" |
| Working tree | clean (no uncommitted user work to protect) |
| Clone | shallow; history starts 2026-11-12 |
| Web package | `bangla-gpt-web` 0.15.0 |

## Gates (all run from `apps/web` on Node 24.22.3 / npm 11.19.1)

| Gate | Command | Result |
|---|---|---|
| Type-check | `npx tsc --noEmit -p .` | pass |
| Lint | `npm run lint` (`--max-warnings 0`) | pass |
| Format | `npx prettier --check src` | pass |
| Unit + coverage | `npm run test:coverage` | **124 / 124 test files pass**; statements 76.58 %, branches 70.07 %, functions 71.91 %, lines 78.76 % (floors 70 / 60 / 60 / 68) |
| Build | `npm run build` | pass; entry JS **117 904 B gzip** of the 125 000 B budget; main CSS 80.35 kB raw / **16.12 kB gzip**; markdown CSS 8.09 kB gzip |
| Dead code | `npm run deadcode` (knip) | pass |
| E2E | `npx playwright test --project=chromium --project=mobile-chromium` (see harness note) | **153 passed, 74 skipped, 0 failed** in 14.0 min |

The 74 skipped e2e tests skip by design on this platform: the visual matrix is Windows-only
(`apps/web/e2e/visual.spec.ts`), the offline-shell and perf traces need the `preview` harness, and the
three-engine suite has its own config.

## E2E harness used here

The suite was run exactly as configured (`apps/web/playwright.config.ts`: real API, seeded SQLite
database, `LLM_PROVIDER=mock`, `JOBS_BACKEND=inline`) with two local-only differences, neither
committed:

1. The API and Vite dev servers were started by hand on the configured ports (8000, 5173) with the
   config's own environment, seed scripts and database recipe; the config's
   `reuseExistingServer: !CI` then reuses them.
2. A wrapper config sets `launchOptions.executablePath` to the container's preinstalled Chromium,
   because the pinned `@playwright/test` 1.65 expects a browser build this container does not have.
   It changes nothing else (projects, retries, workers, timeouts, `serviceWorkers: "block"` all come
   from the repo config).

## Screenshot baseline

109 captures labelled `CURRENT-STATE BASELINE`: 7 public routes, 5 student, 6 teacher, parent,
admin, school; 360×800, 768×1024, 1440×900; light and dark; Bangla; plus the tutor with a real
grounded answer. No horizontal overflow (`scrollWidth − innerWidth = 0` on every capture) and no
console errors. Captures are kept as working evidence and summarised in the preview page; they are not
committed (binary churn, and the repository already holds the reviewed Windows baselines).

## Measurements quoted in the audit

Chromium, Bangla, light theme, signed in as `student2@e2e.test`:

| Measure | 360×800 | 1440×900 |
|---|---|---|
| `.topbar` height | 132 px | 64 px |
| `.bottombar` height | 64 px | 64 px |
| one `.bnav-item` width | 72 px | **288 px** |
| tutor question field | **106 × 46 px at y = 805** (below the fold) | 866 × 48 px |
| home `.quick-grid` height | 399 px | 89 px |

## Known pre-existing CI fact

`apps/web/e2e/visual.spec.ts` compares 60 Windows-rasterised baselines on the `windows-latest` job
only. Any intentional visual change makes that step fail until the baselines are regenerated on that
runner and re-reviewed (`npx playwright test visual --update-snapshots`). This is a property of the
pipeline, not a regression.
