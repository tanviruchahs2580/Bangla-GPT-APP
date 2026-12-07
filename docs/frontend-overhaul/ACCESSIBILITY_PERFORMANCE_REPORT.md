# Accessibility and performance report — "খাতা" pass

Measured 2026-12-07 on this container: Chromium (Playwright), Node 24, a freshly seeded e2e API with
the `mock` answer model. Nothing here was measured on a physical Android device (`AGENTS.md` §13);
the phone figures come from browser viewport emulation and are labelled that way.

## 1. Automated accessibility

| Check | Before | After |
|---|---|---|
| e2e axe sweep, serious + critical (`e2e/axe.spec.ts`: public, student, teacher, parent, admin, school_admin × light/dark × bn/en) | 0 | 0 (all 24 variants pass) |
| Screen-reader tree (`e2e/screen-reader.spec.ts`, reviewed aria baselines) | match | match; `tutor-bn` after the reviewed 2-line move (history after the composer) |
| Keyboard (`e2e/keyboard.spec.ts`: skip link first, tutor send with Enter, evidence dialog traps and restores focus, staff sweep with visible focus) | pass | pass (all specs) |
| Reflow (`e2e/reflow.spec.ts`: 320–1440 px with no element outside the viewport, 200 % text, reduced motion) | pass | pass, plus a new 320 × 256 case: the student nav stays visible |
| Static guards (`contrastTokens`, `formControlBoundary`, `w2_i18n_css_typography`, `reducedMotion`, `mobileSurfaceGuard`) | pass | pass (51/51) |

The Axe MCP server named in the master prompt failed to connect (`CONNECTION_CLOSED`;
`TOOLING_AND_SKILLS.md`), so the repository's own axe-core e2e sweep is the automated bar.

## 2. Contrast of the pairs this pass introduced or re-used

WCAG 2.x relative-luminance formula, computed from the token values in `apps/web/src/styles.css`.

| Pair | Light | Dark | Requirement |
|---|---|---|---|
| Body ink on sheet (`--ink` on `--card`) | 15.08:1 | 14.87:1 | 4.5:1 |
| Ink on inset paper (`--ink` on `--card-2`: source chips, composer tray) | 14.10:1 | 13.88:1 | 4.5:1 |
| Muted on sheet (`--muted` on `--card`: subject class line) | 5.67:1 | 7.86:1 | 4.5:1 |
| Muted on inset paper | 5.30:1 | 7.34:1 | 4.5:1 |
| Citation number (`--brand-strong` on `--brand-soft`) | 8.30:1 | 9.93:1 | 4.5:1 |
| Control boundary (`--line-strong`) on `--card` / `--bg` | 3.76:1 / 3.42:1 | 3.84:1 / 4.19:1 | 3:1 (WCAG 1.4.11) |
| Khata margin (`--margin-rule` on `--card`), decorative | 3.89:1 | 5.89:1 | none (no information) |
| Thread ruling (`--paper-rule` on `--card`), decorative | 1.26:1 | 1.15:1 | none, deliberately faint |

The margin rule repeats a fact that is also in text: the "পাঠ্যবই-সমর্থিত" (textbook-supported)
badge under every grounded answer. A screen reader loses nothing. The citation numbers are generated
content on buttons with an explicit `aria-label`, so their accessible names are unchanged.

## 3. Touch, focus, motion

- **Touch:** every restyled control keeps the 44 px coarse-pointer floor: bottom-nav and rail items,
  header icon buttons (44 × 44 at ≤ 560 px), side-list conversation rows (48 px), composer controls.
- **Focus:** no `overflow: hidden` on the rail, the composer tray or the header, so the global
  `--focus-ring` is never clipped. The sticky history column sits below the header, not under it.
- **Navigation in a short window:** the phone nav hides only on a touch screen while a text field
  has focus (the soft keyboard). A 320 × 256 window, which is 400 % zoom on a 1280 × 1024 desktop
  (WCAG 1.4.10), keeps it; `reflow.spec.ts` asserts that.
- **Keyboard order:** the DOM order and the screen order now match on the tutor page. One recorded
  trade-off: at ≥ 1024 px the nav rail is first on screen but last in the DOM (`DESIGN_SPEC.md` §6).
- **Scrolling on request:** opening a chat from the history scrolls the chat card into view only
  when its top is above the viewport, `behavior: "auto"` under reduced motion (`lib/motion.ts`).
  Focus stays on the control the student used.
- **Motion:** no ambient loop remains (hero aurora, dot drift, sparkle twinkle and the login-splash
  aurora removed). Kept loops are state indicators only. Reduced motion: global kill switch, plus
  the new animations listed in the explicit `animation: none` block (`reducedMotion.test.ts`
  passes).

## 4. Performance

| Measure | Before | After |
|---|---|---|
| App entry JS, gzip (budget 125 000 B) | 117 904 B | 117 897 B |
| Main CSS, raw / gzip | 80.35 kB / 16.12 kB | 82.42 kB / 16.58 kB |
| Student backdrop image per session | 18 KB WebP (80 KB JPEG fallback) | none (files deleted) |
| Infinite decorative animations on student home | 3 (one with a 60 px blur filter) | 0 |
| Infinite decorative animations on login | 1 | 0 |

Lighthouse CI (`apps/web/lighthouserc.json`) runs in CI and was not run here: its numbers depend on
the CI runner and would not be comparable with a container run.
