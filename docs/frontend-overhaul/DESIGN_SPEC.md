# Design spec — "খাতা" (the exercise book)

Frontend overhaul, 2026-12-07. Presentation only; the feature contract is `FEATURE_LOCK_MANIFEST.md`.

## 1. Subject, audience, job

- **Subject:** an NCTB-textbook tutor. The world it lives in is the Bangladeshi classroom: the green
  textbook cover, the ruled *khata* (exercise book) with its margin line, the chalkboard.
- **Audience:** students (often on a 360 px Android phone, sometimes on weak data), and the teachers,
  guardians and administrators around them.
- **Primary job of the interface:** get a child from "I have a question" to "I understand, and I can
  see it came from my textbook" with the least chrome in the way.

## 2. Direction, and what was rejected

**Chosen: evolve the identity, spend boldness in one place.** Bangladesh green stays the brand. The
paper moves from a generic warm cream to a leaf-tinted off-white that belongs to the green. Dark mode
becomes a chalkboard. The one memorable element is **the khata margin rule**: a thin double rule, the
margin line of a school exercise book. It has one meaning, **"this came from your textbook"**, so it
is drawn only where that is true: on a tutor answer the server marked grounded, and down the chapter
reader (which is the textbook). A softer version sits in the two fields where the child writes (home
prompt, tutor question), like the margin of the page they are writing on. A refusal, an ungrounded
answer and a stream still in flight never get it. Supporting it, and quieter: the tutor thread is a
faintly ruled page, and the sources under an answer are numbered like footnotes (১, ২, ৩).

**Devil's-advocate review (2026-12-07), applied before rollout.** Three findings were blocking. (1) A
sticky composer would cover the strategy row, a fresh error, the image-intent chips and the newest
answer lines, and could not help anyway because the card it lives in starts below the fold: the
page order was fixed instead (§6, §7). (2) A margin on every assistant bubble would make refusals
look textbook-backed: it is now grounded-only. (3) "Premium" was being answered mostly by removal:
the margin is now full strength, the thread is ruled, citations are numbered, and before/after
captures are part of the hand-off.

**Final devil's-advocate gate (2026-12-07), applied before hand-off.** Each finding was measured on
the running build before it was fixed (`REGRESSION_REPORT.md` §2):

1. *Opening an old chat on a phone happened off-screen.* With the history below the card, a tapped
   chat replaced a thread the student had scrolled past (card top stayed at y = −227), and a load
   error appeared off-screen. Fix: `loadConversation` calls `revealIfAbove(".chat-card")`
   (`lib/motion.ts`), which scrolls the card back only when its top is above the viewport,
   instantly under reduced motion. The card keeps a `scroll-margin-top` for the sticky header.
   Measured after: card top at y = 76. New e2e: `mobile.spec.ts` "opening a chat from the history
   brings the thread into view".
2. *The "keyboard open" rule hid the only student nav when no keyboard was open.* `(max-width:
   560px) and (max-height: 500px)` also matches 400 % zoom on a 1280 × 1024 desktop (320 × 256 CSS
   px) and split screen. Fix: the nav hides only on a touch screen (`pointer: coarse`) **while a
   text field has focus** (`.shell:has(... :focus)`); a WebView without `:has()` drops the rule and
   keeps the nav. New e2e: `reflow.spec.ts` "a short window with no keyboard keeps the student nav".
3. *The phone composer moved under the nav after the first answer.* The thread had a content height
   (30–46vh), so the first answer grew it by 95 px: the field went from y = 636 to 731 at 360 × 800
   (nav at 736) and to 703 at 360 × 740 (nav at 676). Fix: on phones the thread takes the height
   the screen has left, `clamp(11rem, 100dvh − 33rem, 46dvh)`, with a `vh` fallback. Measured
   after, empty and after one answer alike: field y = 635–681 at 360 × 800, 575–621 at 360 × 740
   (send row ends at 671, nav at 676), 686–733 at 393 × 851. The 740 px caveat is gone.

Also from that review: the rail sat 27 px under the header while an offline or impersonation banner
showed (fixed: the rail's items start 3.25 rem lower while a banner is present; measured first item
at y = 132, header bottom 107). Two items are recorded, not changed: an answer whose post-generation
citation check failed is still `grounded: true` on the server, so it gets the margin exactly as it
already got the "textbook-supported" badge (the persisted `ChatMessage` carries no
`citation_verified`, so the client cannot tell them apart after a reload); and the `tutor-bn.aria.yml`
move was reviewed by its author only, so it needs the user's approval.

Rejected:

- *A new visual identity* — the green brand, the app icon and the welcome artwork are recognised
  equity; the brief says preserve.
- *A second typeface for headings* (e.g. Hind Siliguri 600): +75 KB of Bengali glyphs on the first
  visit of a low-bandwidth product. Hierarchy comes from size, weight and colour in one family.
- *Keeping `#f5f1e8`*: it is almost exactly the warm cream that generated interfaces default to, so
  it reads as template rather than as this product.
- *More gradients, glow and glass*: the previous renovation removed those for good reasons
  (`docs/frontend-renovation/DESIGN-DIRECTION.md` §3). Glass is kept only where it already does a job
  (the sticky header and the nav, so content scrolling underneath stays legible).

## 3. Colour tokens (semantic names; values change, names do not)

| Token | Light (was → now) | Dark (was → now) | Role |
|---|---|---|---|
| `--bg` | `#f5f1e8` → `#f3f5ee` leaf paper | `#12140e` → `#0f1713` chalkboard | page |
| `--bg-elev` | `#fffdf8` → `#fafcf7` | `#1a1c14` → `#141d18` | header, nav, sidebar |
| `--card` | `#ffffff` (kept) | `#1b1e14` → `#16201a` | sheets |
| `--card-2` | `#faf7ef` → `#f6f8f2` | `#21251a` → `#1b2620` | inset areas |
| `--line` | `#e5e0d2` → `#dfe5d8` | `#2c2f22` → `#26332b` | hairlines (decorative) |
| `--line-strong` | `#8f8873` → `#7c8775` | `#6d7459` → `#6d7d72` | control boundary, ≥ 3:1 |
| `--ink` | `#1f291c` (kept) | `#f0efe4` → `#eef3ec` chalk | text |
| `--muted` | `#5d6b57` (kept) | `#a8ab9a` → `#a9b5a9` | secondary text |
| `--margin-rule` | new `#d9536a` | new `#e27a8b` | the khata margin, decorative only |
| `--paper-rule` | new `#dde6ee` | new `#1f2c25` | the thread's horizontal ruling, decorative only |
| `--rail-w` | new `6rem` (96 px at default text size) | — | student nav rail width ≥ 1024 px; grows with text resize |

Brand, semantic and solid-fill tokens are unchanged. Measured with the WCAG formula before editing:
muted text 5.16:1 on light `--bg`, 7.34–8.57:1 on dark surfaces; `--line-strong` 3.42:1 on light
`--bg` and 3.76:1 on `--card`; 3.59–4.19:1 on dark surfaces. The repository's contrast guards are the
binding check.

The margin rule is never text and never a state. It is drawn as **two 1.5 px lines with a 1 px gap**
at full strength on grounded answers and the reader, and as two 1 px lines in the 55 % mix
(`--margin-rule-soft`) in the writing fields. Two thin parallel lines read as a ruled margin, not as
the solid, icon-backed danger treatment. The "supported" badge under an answer stays the textual
signal; the margin adds no information a screen reader misses. The thread's ruling is never behind
text: bubbles are opaque sheets, and the empty state sits on an opaque label.

## 4. Typography

One family: Noto Sans Bengali 400/600/700 (already self-hosted). No `letter-spacing` or
`text-transform` on Bangla. Body line-height 1.7, headings 1.5 (guarded floors 1.6 / 1.5). The tutor
answer and the chapter reader get a reading measure of about 68 characters. Page titles use
`--fs-2xl` at 700 in `--ink`; section titles `--fs-lg` at 700; no all-caps labels, no eyebrows that
carry no information.

## 5. Elevation means something

| Layer | Treatment | Examples |
|---|---|---|
| Page | `--bg` | — |
| Sheet (grouped content, not clickable) | `--card`, 1 px `--line`, no shadow, `--radius-lg` | `.card` sections, tables |
| Tile (clickable) | `--card`, `--elev-1`, lifts to `--elev-2` with a 1 px rise on hover; press scales 0.98 | quick actions, subject cards, quiz options |
| Floating chrome | glass `--bg-elev`, `--elev-2`/`--elev-3` | header, nav, dialogs, toasts |

## 6. Layout and navigation

```
phone (<1024)                         desktop (≥1024), student
┌──────────────────────────┐          ┌────┬────────────────────────────────────┐
│ ▣              🔔 অ ☾ ⇥ │ 56px     │ ▣ বাংলা GPT টিউটর   [ search ]  🔔 অ ☾ ⇥│
│ [ search ............. ] │ 44px     ├────┼────────────────────────────────────┤
├──────────────────────────┤          │ ⌂  │                                    │
│                          │          │ ▢  │   content column, max 1120,        │
│   content (16px gutter)  │          │ ⚡ │   centred in the space right of    │
│                          │          │ 🎓 │   the rail                         │
├──────────────────────────┤          │ ☺  │                                    │
│  ⌂    ▢    ⚡    🎓    ☺  │ 64px     │rail│                                    │
└──────────────────────────┘          └────┴────────────────────────────────────┘
```

- **Phone header: one row plus the search.** The brand mark stays; the wordmark is visually hidden
  under 420 px (the button's accessible name already carries the app name). Icon buttons become
  borderless with a 44 px hit area. Target ≤ 104 px of header (was 132).
- **Student nav:** the same `<nav class="bottombar">` element. Phones: bottom bar with a pill behind
  the active icon. ≥ 1024 px: the bar becomes a fixed left rail (`--rail-w`) under the header, items
  stacked with label under icon. No DOM change, so the aria snapshot holds. **Keyboard order trade-off,
  recorded rather than hidden:** at ≥ 1024 px the rail is the first thing on the left of the screen,
  but in the DOM it follows `<main>`, so keyboard focus reaches it after the page content (as it
  already did with the phone bar, which sits visually after the content). The skip link still
  targets `<main>`. Moving the nav before `<main>` in the DOM would change the aria snapshot and the
  phone reading order; it is listed as a follow-up for the product owner.
- **Tutor:** the chat card comes first and the history (search + conversation chips) follows it in
  the DOM, so focus order matches the screen. On phones the thread takes the height the screen has
  left, so the whole composer sits above the nav before and after the first answer: field
  y = 635 of 800 (286 px wide), y = 575 of 740, y = 686 of 851. Opening a chat from the history,
  which is below the card on phones, scrolls the card back into view. From 1024 px the history
  becomes a 300 px side column, sticky under the header, one compact row per conversation. On a
  touch screen under 560 px wide **and** 500 px tall, which is a portrait phone with the soft
  keyboard open, the bottom nav hides **while a text field has focus**, so the question and its
  answer keep those 64 px; a short window with no keyboard keeps the nav.
- **Rail and banners:** while the offline or impersonation banner shows, the rail's items start
  3.25 rem lower, because the banner pushes the header down until the page scrolls.
- **Staff:** sidebar unchanged in structure; content column widens from 1080 to 1200 px.
- **Alignment:** left-aligned everywhere except the welcome hero and empty states.

## 7. Key surfaces

- **Tutor (core):** the thread is a faintly ruled khata page. A grounded answer is a quiet sheet
  with the margin rule on its left and a ~68-character measure; sources sit at its foot as numbered
  citations (১, ২, ৩ in Bangla, 1, 2, 3 in English; generated content on buttons whose `aria-label`
  is explicit, so accessible names do not change). The user's question is a solid green bubble on the
  right. On phones the composer is a tray: the field takes the whole row, attach / voice / send sit
  beneath it, send on the right. The composer is **not** sticky (see §2); it stays put because the
  thread above it has a fixed, screen-derived height on phones (§6).
- **Chapter reader:** the margin rule runs down the textbook text, which gets the same reading
  measure; the chapter title now leads its section headings.
- **Student home:** the hero keeps its green and the prompt, now static; the prompt field gets the
  soft margin. Quick actions become a 2 × 2 grid on phones.
- **Learn:** subject cards read like textbook covers: icon and progress ring on the top row, the
  subject name at body size, left-aligned (it was the browser's centred 13 px button text).
- **Quiz / me:** inherit sheets, tiles and chips; no structural change.
- **Staff dashboards:** a wider column (1200 px), sheets instead of shadowed cards, and the active
  sidebar item marked by a green edge. *The KPI-tile restyle proposed for U-08 was not built*: the
  stat tiles are shared with views this pass did not review, so it is a follow-up.
- **Public pages:** artwork and layout kept; they inherit the tokens.

## 8. Motion

Durations stay on the existing tokens (`--m-fast` 150 ms, `--m-med` 250 ms). One orchestrated
moment: a 260 ms fade-and-settle of the page content on route change (`--m-page`), plus a 40 ms
stagger on the four home tiles only. Responsive motion: nav pill, tile lift, button press. **No
ambient loop remains** (the three hero loops and the login-splash aurora drift are gone). Loops that
stay are state indicators, each tied to something happening: spinners, skeleton shimmer, the typing
dots and stream pulse while an answer streams, and the voice-recording pulse.
`prefers-reduced-motion` is handled by the existing global kill switch, which already neutralises
duration, delay and iteration count, and the new animations are also listed in the explicit
`animation: none` block.

## 9. Accessibility acceptance

- Every existing guard keeps passing, except the Windows pixel baselines (§10); no assertion is
  loosened. One reviewed snapshot moves: `tutor-bn.aria.yml`, by exactly the two history-search
  lines that follow the DOM move.
- 44 px coarse-pointer floor on every restyled control.
- Focus ring never clipped by the rail, the composer or the header.
- Light/dark × bn/en axe sweep at the e2e level: no new serious or critical violation.
- The aria snapshots for login match unchanged; the tutor snapshot matches after the two-line move.

## 10. Known consequence

The 60 Windows-rasterised visual baselines (`apps/web/e2e/visual.spec.ts`) will not match a
redesigned UI. They run inside the `quickstart-windows` job of `.github/workflows/ci.yml` (the
"Visual regression matrix" step), so **that job will go red on this branch**, and a red visual step
also hides the README quick-start result the same job proves. The baselines are current-state
captures, not approved targets (`AGENTS.md` §16). They have to be regenerated on a Windows machine or
runner (`npx playwright test visual --update-snapshots`) and re-reviewed. That cannot be done from
Linux: cross-OS rasterisation differs by 3–5 %. No regeneration path exists in CI today; adding one
(an opt-in `--update-snapshots` run with the PNGs uploaded as an artifact) is a workflow change, and
the workflow-table guard freezes the job set, so it is left for the user to approve rather than
done here. **Merge blocker:** regenerate and review those baselines before this branch merges.

The `guardrails` job's `check_changelog.py` will also be red until the root `CHANGELOG.md` is
regenerated by its owner (`apps/api/scripts/gen_changelog.py`, Principal Architect, `AGENTS.md` §11).
This pass does not edit that file; its own record is `docs/frontend-overhaul/CHANGELOG.md`.
