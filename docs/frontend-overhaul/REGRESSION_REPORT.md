# Regression report — "খাতা" pass

Base `31e3e60` against the working tree of `claude/intelligent-mayer-f9gnd5`, 2026-12-07. Every
command runs from `apps/web` on Node 24, the way `BASELINE.md` ran it.

## 1. Gates

| Gate | Before | After |
|---|---|---|
| `npx tsc --noEmit -p .` | pass | pass |
| `npm run lint` (`--max-warnings 0`) | pass | pass |
| `npx prettier --check src` | pass | pass |
| `npm run test:coverage` | 124 files / 592 tests pass; 76.58 / 70.07 / 71.91 / 78.76 % | 125 files / 597 tests pass (5 new in `motionScroll.test.ts`); 76.61 / 70.12 / 71.95 / 78.79 % |
| `npm run build` + bundle budget | pass; entry 117 904 B gzip | pass; entry 117 897 B gzip |
| `npm run deadcode` (knip) | pass | pass |
| `npx tsc --noEmit -p e2e/tsconfig.json` | pass | pass |
| `python apps/api/scripts/check_doc_paths.py` (repo root) | — | pass: all 394 paths in 152 markdown files exist |
| e2e, chromium + mobile-chromium, fresh seeded database | 153 passed, 74 skipped, 0 failed (227 tests) | 155 passed, 74 skipped, 0 failed (229 tests: the baseline's 227 plus 2 new) |
| Windows visual matrix (CI only) | 60 baselines match | **will fail**: baselines show the old design (see §4) |

## 2. e2e detail

Two full runs on the after tree, each on a freshly seeded database (the baseline's condition), with
`playwright.local.config.ts` against the Vite dev server, chromium plus mobile-chromium:

| Run | Tree | Result |
|---|---|---|
| A | the redesign, before the final devil's-advocate fixes | 153 passed, 74 skipped, 0 failed, 13.9 min |
| B | final tree, with those fixes and their 2 new tests | 155 passed, 74 skipped, 0 failed, 14.1 min |

The 74 skipped tests are the same in every run, base included: the Windows pixel baselines and the
specs that need the preview harness or another engine. The two new tests are
`mobile.spec.ts` "opening a chat from the history brings the thread into view" (360 × 800: the
question field stays above the nav after an answer, and the chat card comes back on screen after a
chat is opened from the history) and `reflow.spec.ts` "a short window with no keyboard keeps the
student nav" (320 × 256).

Measured on the running build before and after the fixes (`DESIGN_SPEC.md` §2):

| Check | Before the fixes | After |
|---|---|---|
| Field after the first answer, 360 × 800 (nav top 736) | y = 731–777, under the nav | y = 635–681, same as empty |
| Field after the first answer, 360 × 740 (nav top 676) | y = 703–749, under the nav | y = 575–621; send row ends at 671 |
| Field after the first answer, 393 × 851 (nav top 787) | not measured | y = 686–733 |
| Chat card top after opening a chat from the history | −227 (off-screen) | 76 |
| Student nav in a 320 × 256 window | hidden | visible |
| First rail item vs header while offline, 1280 px | item at 80, header ends at 107 | item at 132 |

### The first after-run, and why it was discarded

The first after-run used the same SQLite file as the baseline run and four screenshot sweeps, so the
data no longer matched the seed. The e2e teacher had classes with 200 and 14 students, and the e2e
student had more than eight newer chats. That run failed six tests:

- four `axe.spec.ts` teacher variants: `scrollable-region-focusable` on the weakness-heatmap
  `.table-wrap`, which only overflows once a class has about 14 students;
- `keyboard.spec.ts:230`: the 60-stop tab budget, exceeded by a 200-student roster;
- `keyboard.spec.ts:177`: the seeded "E2E long history" chat had dropped out of the eight most
  recent chats the tutor lists.

None of the six touches code this pass changed. The analytics markup and `.table-wrap` CSS are
byte-identical to base, and the only change near them widens the staff column, which reduces
overflow. The run was stopped and repeated on a fresh seed, the baseline's condition. The two real
defects it exposed are recorded as X-05 and X-06 in `CURRENT_UX_AUDIT.md`, and X-05 is queued as a
separate task.

## 3. Feature lock

Every flow in `FEATURE_LOCK_MANIFEST.md` §4 still has a passing test. No route, API call, storage
key, i18n key or handler changed. The DOM changes are limited to those listed in manifest §6: one
block moved, one fragment became a generic `div`, one class name added, and one aria snapshot follows
the move by two lines. One behaviour was added because the move needed it: opening a chat from the
history scrolls the chat card back into view when it is above the viewport (manifest §6).

## 4. Known red after merge, until someone acts

1. **Windows visual matrix** (`quickstart-windows` job): the 60 baselines must be regenerated on
   Windows (`npx playwright test visual --update-snapshots`) and reviewed.
2. **`check_changelog.py`** (`guardrails` job): the new commit is not yet in the root
   `CHANGELOG.md`. That file is generated (`apps/api/scripts/gen_changelog.py`) and owned by the
   Principal Architect (`AGENTS.md` §11), so it is not edited here. (Locally this check also reports
   missing tags, because the clone is shallow and has no tags. That part is an artefact of the
   clone.)
