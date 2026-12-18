# Dependency risk waiver register

A waiver says: *we know about this, we are choosing not to fix it yet, and
here is why and when we will reconsider.*

There was no register, so two High advisories in the development dependency
graph had been noted in a comment and then forgotten (F-030). An unrecorded
decision to defer is indistinguishable from not having looked.

## How a waiver works

1. Add a row below with the advisory id, the package, and a date.
2. State the exposure in one sentence: who can reach it, and what it gives
   them. "Dev-only" is an exposure, not a dismissal.
3. State the compensating control that exists **today**.
4. Give an expiry date. A waiver without an expiry is a permanent
   exception wearing a date.

A waiver expires into the backlog automatically. When it does, either fix
it or write a new row explaining why the date moved — a row that quietly
changes its date is worse than no register.

## Current waivers

| Advisory | Package | Severity | Exposure | Control today | Raised | Expires |
|---|---|---|---|---|---|---|
| GHSA-238p-pmpm-9mq7 (`katex` prototype pollution) | `katex` via `rehype-katex` / `micromark-extension-math` | Low | Production dependency, but the vulnerable path requires untrusted LaTeX input rendered with `trust: true`; the app renders only server/tutor-generated maths and never enables trust for student-supplied LaTeX. Fix requires major bumps of `rehype-katex`/`remark-math` (WP-63 bundle work). | `npm audit` shows 0 critical / 0 high after the Vite 8 + Capacitor 8 upgrades (2026-12-18); CI gates production-high and all-deps-critical. | 2026-12-18 | 2027-01-17 |

Closed 2026-12-18: the two Vite-5-era High waivers (`source-map-js`,
`vite` `server.fs.deny`) left the register when Vite moved to 8.4.4 —
`npm audit` no longer reports them. The `tar` High via `@capacitor/cli` 7
also cleared with the Capacitor 8 upgrade.

## Explicitly not waived

- **Any advisory in the production dependency set** (`pip-audit` over
  `constraints.txt`, `npm audit --omit=dev`, Trivy over the built image).
  These fail CI rather than being triaged here.
- **Any advisory in a direct runtime dependency** of the API or the web
  app. Fix or pin; do not defer.

## Re-checking

Advisory data is refreshed by:

```bash
python -m pip_audit -r apps/api/constraints.txt
npm audit --audit-level=high --omit=dev --prefix apps/web
```

The dev-graph advisories above are deliberately **not** in CI: gating on
them would red the build for findings that are unreachable in any deployed
artifact, and a permanently red gate is a permanently ignored gate. This
register is where that decision is recorded instead.
