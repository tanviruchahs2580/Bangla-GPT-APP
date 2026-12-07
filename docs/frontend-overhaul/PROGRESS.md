# Progress — frontend overhaul, "খাতা" pass

Base commit `31e3e60`, branch `claude/intelligent-mayer-f9gnd5`, 2026-12-07.

| Phase | Output | Status |
|---|---|---|
| 0. Tooling and baseline | `TOOLING_AND_SKILLS.md`, `BASELINE.md` | done: every gate green at base; e2e 153 passed / 74 skipped / 0 failed |
| 1. Feature lock | `FEATURE_LOCK_MANIFEST.md` | done: adopts the 222-ID register of `docs/frontend-renovation/` plus F-001..F-006 |
| 2. Audit and spec | `CURRENT_UX_AUDIT.md`, `DESIGN_SPEC.md` | done: U-01..U-12, X-01..X-06; devil's-advocate review applied (§2 of the spec) |
| 3. Design system | tokens, elevation, typography in `apps/web/src/styles.css` | done |
| 4. Shell and routes | nav rail, phone header, tutor layout, home, learn, reader, staff column | done; staff KPI tiles (U-08) not built, recorded as a follow-up |
| 5. Motion | one page-enter moment, home-tile stagger, all ambient loops removed | done |
| 6. Regression | `REGRESSION_REPORT.md`, `ACCESSIBILITY_PERFORMANCE_REPORT.md` | done: final e2e 155 passed / 74 skipped / 0 failed on a fresh seed; axe 0 serious or critical in 24 variants |
| 7. Hand-off | `CHANGELOG.md`, preview page, final devil's-advocate gate, final report | done: final devil's-advocate gate applied (three fixes, measured); committed locally, push awaits approval (`AGENTS.md` §14) |

## Decisions taken during implementation

1. **Composer: page order, not stickiness.** The first pass made the composer sticky on phones.
   The 360 px capture showed the field still off-screen, because history sat above the chat card
   and a sticky element cannot leave its card. The devil's-advocate review also showed that a
   stuck composer covers the strategy row, errors, the image-intent chips and the newest answer
   lines. The fix moved `<TutorHistory>` below the card, with no prop or handler change.
2. **The margin has one meaning.** It is drawn only on `grounded` answers and the chapter reader,
   never on a refusal. This was checked against every refusal path in
   `apps/api/src/bangla_gpt_api/services/tutor.py`, all of which return `grounded=False`.
3. **No horizontal-scroll chip rows.** `e2e/reflow.spec.ts` fails any element that paints outside
   the viewport at 320–1440 px, so history and strategy chips keep wrapping.
4. **Ratchets held, not raised.** `pageSizeRatchet.test.ts` ceilings are met: `TutorThread.tsx`
   297/297 (the grounded class name was chosen so the line fits the 80-column print width), and
   `AITutorPage.tsx` went down from 713 to 711 when its two scroll calls moved into `lib/motion.ts`,
   so its ceiling drops to 711.
5. **Fair e2e comparison.** The first after-run used a database polluted by capture runs and the
   baseline e2e run (the e2e teacher had a 200-student class). Six failures came from that data, not
   from the change. The run was stopped and repeated on a freshly seeded database, the same condition
   as the baseline. The data-dependent defects found are recorded as X-05 and X-06.
6. **The final devil's-advocate gate found three real defects, each measured before it was fixed**:
   a chat opened from the history on a phone changed off-screen; the "keyboard open" rule hid the
   only nav in a 320 × 256 window; and the phone composer went under the nav after the first answer.
   Fixes and numbers: `DESIGN_SPEC.md` §2. The full e2e suite was then run again on a fresh seed.

## Not done, on purpose

- Root `CHANGELOG.md` (Principal Architect only), coverage thresholds (QA only), CI workflows.
- Regenerating the 60 Windows visual baselines: Windows-only, and needs review.
- Pushing: `AGENTS.md` §14 asks for approval first.
