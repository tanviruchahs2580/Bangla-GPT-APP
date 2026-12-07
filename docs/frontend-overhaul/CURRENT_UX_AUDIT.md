# Current UX audit — prioritised (2026-12-07, HEAD `31e3e60`)

**Status of the screenshots referenced here:** `CURRENT-STATE BASELINE`, never approved design targets
(`AGENTS.md` §16). 109 captures: every route of every role, 360×800 / 768×1024 / 1440×900, light and
dark, Bangla UI, real API with the seeded e2e accounts and the deterministic `mock` provider. No
capture showed horizontal overflow or a console error.

**Method.** Heuristic review of the captures, plus geometry measured in Chromium (Playwright
`getBoundingClientRect`). No user research was done and none is claimed.

## 1. What already holds (do not regress)

The previous renovation (`docs/frontend-renovation/`) left a disciplined base: semantic tokens with
executable contrast guards, one Bangla font stack with `font-synthesis: none`, a reduced-motion kill
switch, a 44 px coarse-pointer tap floor, shared Skeleton/EmptyState/ConfirmDialog primitives, an
accessible ResponsiveTable, light/dark parity, bn/en parity, and an aria-tree snapshot of the tutor. The
problems below are about **hierarchy, density and identity**, not about broken behaviour.

## 2. Findings, ranked by user impact × frequency

| # | Sev | Where | Evidence | Consequence | Proposed fix |
|---|---|---|---|---|---|
| U-01 | **P0** | Tutor, 360×800 | The question field measures **106 × 46 px** and starts at **y = 805**, below the first screen. | On the most-used phone size, a child opening the tutor cannot see where to type and gets a field ~10 Bangla characters wide. This is the product's core action. | Reflow the composer on narrow screens: the field takes the full row, actions sit beneath. Tighten the stack above the thread on phones. |
| U-02 | **P1** | Student shell, 360×800 | Topbar **132 px** (brand row, icon row, search row) + bottom bar **64 px** = **196 px, 24.5 %** of the viewport is chrome on every student page. | Less room for the lesson and the answer; the hero and tutor are pushed down. | One-row header on phones (brand mark + actions), the search on a slim second row: target ≤ 104 px. Borderless icon buttons (44 px tap area kept). |
| U-03 | **P1** | Student shell, ≥1024 px | The 5-item bottom bar stays at desktop widths: each item is **288 px** wide at 1440. | Navigation reads as a stretched phone UI; targets are far from content; it covers the page foot. | Same `<nav>` element restyled as a left rail ≥ 1024 px (no DOM change, so the aria snapshot and keyboard order hold). |
| U-04 | **P1** | All pages | Nearly every section is a white card with the same radius and shadow (the "card kit"); cards nest in cards on `/student/me` and `/admin`. | Elevation carries no meaning; nothing tells the eye what is primary or what is clickable. | Elevation hierarchy: page sections become flat "sheets"; only clickable tiles lift; only floating chrome (topbar, nav, dialogs, toasts) casts shadows. |
| U-05 | **P1** | Student pages | A full-bleed photo backdrop of clip-art bulbs, books and caps sits behind every page (`student-bg.webp`, 18 KB, plus 80 KB JPEG fallback). | Visual noise behind reading content; an extra download on every student session. | Remove it; let the paper surface and one subject-specific motif carry identity. Low-data mode already proved the UI works without it. |
| U-06 | **P2** | Student home, 360 | Four quick-action tiles stack full-width: **399 px** tall for four links. | The progress snapshot is pushed below two screens. | 2×2 grid of compact tiles on phones. |
| U-07 | **P2** | Tutor answer | The answer bubble has a heavy left indigo border; section headings, the confidence label, the grounding badge, source chips and five control rows all compete at one weight. | The learning content does not dominate; "is this from my textbook?" is not visually answered at a glance. | Treat the answer as a textbook page: quiet surface, notebook-margin rule, sources as footnote-style citations. |
| U-08 | **P2** | Staff dashboards, 1440 | Stat tiles are small boxes with the number and label at similar visual weight; quick-create tiles float with uneven gaps. | Scanning numbers is slow; the dashboard feels unfinished. | KPI tiles (large numeral, muted label), even grid gaps. |
| U-09 | **P2** | Identity | Background `#f5f1e8` is a warm cream that is now a common default of generated interfaces; dark mode is an olive-black. Neither says "Bangladeshi classroom". | The product looks like a template rather than like itself. | Evolve, don't replace: keep Bangladesh green; move the paper to a leaf-tinted off-white; dark mode becomes a chalkboard green-black. Every pair re-checked by the contrast guards. |
| U-10 | **P3** | Motion | Hover lift on many cards, per-button effects; no single orchestrated moment. | Motion is ambient rather than informative. | One page-enter fade on route change, nav indicator transition, press feedback; nothing looping. Reduced motion stays a full experience. |
| U-11 | **P2** | Tutor, 360×800 | Found on the first implementation pass: eight conversation chips (two rows each for long titles) and the history search sit **above** the chat card, about 430 px. A sticky composer cannot fix it, because a sticky element cannot leave its own card and the card starts below the fold. | U-01's root cause is the order of the page, not the composer. | Chat first, history after it (DOM order, so focus and reading order match the screen); a side column from 1024 px. |
| U-12 | **P3** | Motion | Three infinite decorative loops behind the home prompt (16 s aurora with a 60 px blur, 26 s dot drift, 2.6 s sparkle twinkle), a 16 s aurora loop on the login splash, and a staggered fade on every `.stack` that raced the e2e axe sweep. | Constant GPU work on low-end phones behind a form a child is filling in. | Static hero and splash; keep one page-enter moment and a short stagger on the four home tiles only. |

## 3. Accessibility observations (baseline)

- e2e axe sweep: see `BASELINE.md` for the measured result per role/theme/language.
- Tap targets: the 44 px floor exists for coarse pointers; the redesign must keep it on every control it
  restyles (bottom nav, header icons, chips).
- Focus: a visible ring exists (`--focus-ring`); the new chrome must not clip it (`overflow: hidden`
  on the rail or the composer would).

## 4. Pre-existing product issues (recorded, not changed here)

These are behaviour or content decisions. Changing them would alter the feature contract, so they are
recommendations for the product owner, not part of this overhaul.

| # | Issue | Evidence |
|---|---|---|
| X-01 | Two of the four home quick actions ("ছবির প্রশ্ন" and "AI টিউটর") open the same route with no state, so "image question" does not open the image picker. | `apps/web/src/pages/student/HomePage.tsx:200`, `:231` |
| X-02 | The welcome page shows "১০০% বাংলা-প্রথম অভিজ্ঞতা" as a statistic. It is a positioning claim, not a measurement. | `/welcome` capture; `landingStats.test.ts` pins the block |
| X-03 | Source chips can repeat the same label (two "কোষ" chips for two chunks of one chapter), which reads as a duplicate. *Mitigated visually by the overhaul's numbered citations (১, ২, ৩); the duplicate labels themselves come from the API and are unchanged.* | tutor answer capture |
| X-04 | Footer separators are literal middle dots inside the accessible tree (the aria snapshot pins them). | `tutor-bn.aria.yml` |
| X-05 | The teacher weakness heatmap's `.table-wrap` scrolls horizontally once a class has ~14 students, but is not focusable and has no focusable content, so keyboard users cannot scroll it (axe `scrollable-region-focusable`, serious). The bespoke wraps in `ClassesPage.tsx` and `CreateHub.tsx` and the shared `ResponsiveTable.tsx` have the same shape. Found when a polluted e2e database gave the e2e teacher real classes; on the freshly seeded database the table is empty and the axe gate passes, both before and after this overhaul. | `apps/web/src/pages/teacher/AnalyticsPage.tsx:225` |
| X-06 | `keyboard.spec.ts` sweeps the teacher classes screen with a 60-stop budget, which a class of 200 students (one "খুলুন" button each) exceeds. The test is correct for the seeded data; the page has no way to skip a long roster by keyboard. | `apps/web/e2e/keyboard.spec.ts:230` |
