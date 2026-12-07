# Frontend overhaul changelog — "খাতা" pass (2026-12-07)

This is the overhaul's own change record. The repository's root `CHANGELOG.md` belongs to the
Principal Architect (`AGENTS.md` §11) and is not edited here. Base commit `31e3e60`.

Presentation only: no route, API call, storage key, i18n string, auth rule or backend file changed.

## Tokens (`apps/web/src/styles.css`)

- Light paper `--bg` `#f5f1e8` → `#f3f5ee`, with `--bg-elev`, `--card-2`, `--line` and
  `--line-strong` re-hued to match (`--line-strong` `#7c8775`: 3.76:1 on `--card`, 3.42:1 on `--bg`).
- Dark theme becomes a chalkboard: `--bg` `#0f1713`, `--card` `#16201a`, `--ink` `#eef3ec`,
  `--line-strong` `#6d7d72` (3.59–4.19:1 on every dark surface).
- New: `--margin-rule` (`#d9536a` / `#e27a8b`), `--margin-rule-soft`, `--paper-rule`
  (`#dde6ee` / `#1f2c25`), `--rail-w` (`6rem`, 96 px at default text size; it grows with text resize), `--m-page` (260 ms).
- The theme colour follows the dark `--bg` everywhere it is written down: `index.html` meta,
  `src/lib/theme.ts` `THEME_META_COLORS.dark`, `public/offline.html`, `public/manifest.webmanifest`
  `background_color`. `src/test/mobileSurfaceGuard.test.ts` pins that literal and moves with it.

## Shell

- Student nav: the same `<nav class="bottombar">` element. Phones get a pill behind the active icon;
  from 1024 px it becomes a left rail under the header (`6rem`: a fixed 96 px rail let the label অনুশীলন paint 1 px off-screen at 200 % text, caught by `e2e/reflow.spec.ts`). No DOM change.
- Phone header: borderless 44 px icon buttons; under 420 px the wordmark is visually hidden (the
  brand button's accessible name already carries it). Measured 132 → 90 px at 360 × 800.
- On a touch screen under 560 px wide and 500 px tall (a portrait phone with the keyboard open),
  the bottom nav hides while a text field has focus. A short window with no keyboard keeps it
  (`reflow.spec.ts`, 320 × 256).
- While the offline or impersonation banner shows, the rail's items start 3.25 rem lower, clear of
  the header the banner pushes down (measured: first item at y = 132, header bottom 107).
- Staff column 1080 → 1200 px; the active sidebar item gets a green edge.
- Removed the clip-art student backdrop (`src/assets/student-bg.webp` 18 KB, `.jpg` 80 KB, both
  deleted) and the second body glow layer.

## Surfaces

- `.card` is a flat sheet (hairline, no shadow); only clickable tiles lift on hover.
- Home: the hero is static (three infinite loops removed: 16 s aurora with a 60 px blur, 26 s dot
  drift, 2.6 s sparkle twinkle). Quick actions become a 2 × 2 grid on phones.
- Login splash: the 16 s infinite aurora drift is removed; the glow stays, static.
- Tutor:
  - `AITutorPage.tsx`: `<TutorHistory>` moved below the chat card (same props), `<main>` gains
    `tutor-main`. At 360 × 800 the question field went from 106 px wide below the screen (y = 805
    on the baseline seed) to 286 px wide at y = 635, with the send row ending at 731, above the nav
    at 736; at 360 × 740 the whole composer ends at 671, above the nav at 676. From 1024 px the
    history is a sticky 300 px side column.
  - Phone thread height: `clamp(11rem, 100dvh − 33rem, 46dvh)` (a `vh` line first as the fallback),
    so the composer does not move when the first answer arrives. It used to be 30–46vh by content,
    and the first answer pushed the field from y = 636 to 731, under the nav.
  - `TutorHistory.tsx`: fragment → `<div className="tutor-side">`.
  - `TutorThread.tsx`: assistant bubbles get `grounded` when `m.grounded` is true. The khata margin
    is drawn only on those, never on a refusal or a stream still in flight.
  - The thread is a faintly ruled page (`--paper-rule`, scrolls with the content, off in low-data
    mode); the empty state sits on an opaque label so no rule crosses text.
  - Sources are numbered citations: `counter(source, bengali)`, decimal under `html[lang="en"]`.
  - Phone composer: a tray, with the field on the full first row and attach / voice / send beneath.
    Not sticky.
- Learn: subject cards are left-aligned grids (icon + ring on the top row, the name at body size);
  they used to inherit the browser's centred 13 px button text.
- Chapter reader: khata margin and a 68 ch measure on the textbook text; the chapter title now leads
  its section headings.
- Home prompt and tutor field: the soft margin (background image only, so no contrast pair moved).

## Motion

- One page-enter (260 ms translate + fade, `animation-fill-mode: backwards`, so no containing block
  is left on `.shell-main` for fixed descendants) and a 40 ms stagger on the four home tiles.
- The stagger on every `.stack` / grid is removed (it raced the e2e axe sweep).
- All new animations are in the explicit `animation: none` reduced-motion block as well as under
  the global kill switch.

## Behaviour addition (final devil's-advocate gate)

- `apps/web/src/lib/motion.ts`: `scrollBehavior()` ("smooth" unless reduced motion) and
  `revealIfAbove(selector)`. `AITutorPage.tsx` uses the first for the thread's existing auto-scroll
  (same behaviour, one line instead of four) and calls the second in `loadConversation`, so a chat
  opened from the history below the card on a phone brings the card back into view (measured: card
  top −227 → 76). `.chat-card` gets a `scroll-margin-top` for the sticky header.

## Tests and snapshots

- `e2e/__screenshots__/screen-reader.spec.ts/tutor-bn.aria.yml`: the history search's textbox and
  button moved after the composer, matching the DOM move. No node added, removed or renamed. The
  spec passes (4/4).
- New: `src/test/motionScroll.test.ts` (5 tests), `e2e/mobile.spec.ts` "opening a chat from the
  history brings the thread into view" (also asserts the field stays above the nav after an answer
  at 360 × 800), `e2e/reflow.spec.ts` "a short window with no keyboard keeps the student nav".
- No assertion loosened, no ceiling or threshold raised. The page-size ratchet holds:
  `AITutorPage.tsx` 711 (its ceiling lowered from 713 to 711), `TutorThread.tsx` 297/297,
  `TutorHistory.tsx` 130/130.

## Known consequence

The 60 Windows pixel baselines (`e2e/visual.spec.ts`, CI `quickstart-windows` job) no longer match
and must be regenerated on Windows and re-reviewed before merge. See `DESIGN_SPEC.md` §10.
