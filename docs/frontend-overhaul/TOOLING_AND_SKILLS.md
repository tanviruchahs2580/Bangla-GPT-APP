# Tooling and skills — frontend overhaul (2026-12-07)

What was discovered, what was used, and what could not be used. Nothing was installed globally and no
Claude Code configuration was changed.

## Runtime

| Tool | Version | Source | Note |
|---|---|---|---|
| Claude Code | 2.1.337 | session runtime | cloud container session |
| Node | 24.22.3 | `/opt/node24` (preinstalled) | the default `node` on `PATH` is 22, which `engines.node >=24 <25` rejects; every web command in this overhaul ran on Node 24 |
| npm | 11.19.1 | bundled with Node 24 | `npm ci` from `apps/web/package-lock.json`, no lockfile change |
| Python | 3.12 | `/usr/bin/python3.12` | the default `python3` is 3.13, outside the CI matrix (3.11/3.12); a repo-local `.venv` (gitignored) was built with `--require-hashes -r constraints.txt` exactly as CI does |
| Chromium | build 1243 | `/opt/pw-browsers` (preinstalled) | the repo pins `@playwright/test` 1.65, whose expected browser revision is not in the container; e2e runs used an untracked wrapper config that only sets `executablePath` (see `BASELINE.md`) |

## Skills (Claude Code)

| Skill | Used | Why |
|---|---|---|
| `frontend-design` | yes | design-direction calibration; its list of generated-design defaults is the reason the paper tone and the card kit were re-examined (`DESIGN_SPEC.md` §2) |
| `devils-advocate` (agent) | yes | requested by the user; run on the design spec before implementation and on the final report |
| `design:accessibility-review`, `design:ux-copy`, `design:design-system` | available, not invoked | the repository's own guard tests (contrast, boundary, typography, reduced motion, keyboard, axe) are stricter and executable; copy was not rewritten in this scope |
| `axe-accessibility:*` | not usable | its MCP server failed to connect in this session (`CONNECTION_CLOSED`); the repo's own `@axe-core/playwright` sweep was used instead |

## MCP servers

| Server | State | Use |
|---|---|---|
| claude-artifacts | connected | private preview page of before/after screenshots (link in the final report) |
| axe MCP | failed to connect | replaced by `@axe-core/playwright` (already a devDependency) |
| Figma | needs authorisation | not needed: the repository has no Figma source |
| GitHub | via `gh api` | not used; the branch is committed locally and not pushed (`AGENTS.md` §14 asks for approval first) |

No browser-automation MCP was installed: Playwright is already a project devDependency and a
preinstalled library, which covers screenshots, interaction and axe.

## Repository tooling relied on (already present, unchanged)

- Vitest 4 + Testing Library + jsdom: 124 unit/component test files, including CSS guard tests that
  parse `apps/web/src/styles.css` (contrast pairs, form-control boundary, Bangla typography, reduced
  motion, iconography, tap targets, safe areas).
- `@axe-core/playwright` and `axe-core`: browser and jsdom axe sweeps.
- Playwright e2e suite (`apps/web/e2e/`), seeded with the repo's own `seed_e2e_users.py` against the
  real API on the deterministic `mock` LLM provider.
- ESLint 9 with `jsx-a11y`, Prettier 3, knip (dead code), TypeScript 5.6 strict.
- The build's bundle-budget plugin (`apps/web/vite.config.ts`): entry ≤ 125 000 B gzip, route ≤ 110 000 B.

## Dependencies

None added, none removed, none upgraded.
