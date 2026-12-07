# Feature Lock Manifest — frontend overhaul (2026-12-07)

**Contract.** This overhaul changes presentation only. Every route, guard, control, form, API call,
storage key, stream, media flow and state listed or referenced here must behave after the overhaul
exactly as it did at the starting commit `31e3e60`. Behaviour wins over any visual requirement.

## 1. Row-level inventory: adopted, not re-derived

The row-level register already exists and carries stable IDs:
`docs/frontend-renovation/FEATURE-LOCK-REGISTER.md` (222 feature rows, derived 2026-11-11 from full
reads of every page and component). This overhaul **adopts those IDs** (`SHL-*`, `WEL-*`, `AUTH-*`,
`STU-HOME-*`, `LEARN-*`, `READ-*`, `PRAC-*`, `ASK-*`, `CHAT-*`, `QUIZ-*`, `ME-*`, `TCH-*`, `PAR-*`,
`ADM-*`, `SCH-*`, `LGL-*`, `STA-*`, `MNT-*`) rather than minting a parallel numbering that would drift.

Re-deriving 222 rows would duplicate a reviewed artefact. Instead, §2 records what has
**changed in the web UI since that register was written**, so the two together cover HEAD.

## 2. Delta since the register (web UI commits 2026-11-12 → HEAD)

The clone is shallow (history starts 2026-11-12), so this delta is complete for that window.
Commits read: `334c1fe`, `426bcdd`, `6dee113`, `034b728`, `def8447`, `94c636d`.

| ID | Feature | Where | Behaviour that must hold | Guard |
|---|---|---|---|---|
| F-001 | ConfirmDialog for destructive/abortive actions (admin impersonation reason, tutor chat delete) | `apps/web/src/components/ui.tsx` | cancel / Esc / backdrop = no action; focus trapped and restored | `confirmDialog.test.tsx`, `e1InteractionGuard.test.ts` |
| F-002 | Toast tones info/success/danger with icon | `apps/web/src/lib/toast.ts` | default tone unchanged for old call sites; exit on motion tokens | `e1InteractionGuard.test.ts` |
| F-003 | Shared Skeleton loading surfaces + EmptyState primitive | `ui.tsx`, pages | skeletons `aria-hidden`, a `role=status` announcement kept; empty ≠ loading ≠ error | `e2LoadingGuard.test.ts`, `emptyState.test.tsx` |
| F-004 | ResponsiveTable with opt-in mobile card fallback (17 tables) | `apps/web/src/components/ResponsiveTable.tsx` | columns, actions, role restrictions, captions, `data-label` per cell under 760 px | `responsiveTable.test.tsx`, `e3TableGuard.test.ts` |
| F-005 | Staff page context line under parent/admin titles | parent/admin pages | present | `e3TableGuard.test.ts` |
| F-006 | Android hardware back: blur editable → close overlay → confirm resumable state (quiz attempt, streaming answer) → in-app history → exit at root | `apps/web/src/lib/nativeBackButton.ts`, `AppShell.tsx` | priority order and confirm copy unchanged; inert in browser/PWA | `nativeBackButton.test.ts` |

## 3. Route-to-feature matrix

Every route below exists in `apps/web/src/App.tsx` at `31e3e60`. Guard = what `App.tsx` enforces.
"After" says where the feature appears in the redesigned UI; "Verified by" is the executable check
re-run after the overhaul (results in `REGRESSION_REPORT.md`).

| Route | Guard / role | Feature families | After the overhaul | Verified by |
|---|---|---|---|---|
| `/` | redirect by role (`ROLE_HOME`), `/welcome` when anonymous | — | unchanged | `routingTable.test.tsx`, `routeBoundaries.test.tsx` |
| `/welcome` | anonymous; signed-in → role home | WEL-* | same blocks, same order | `welcome.test.tsx`, `axeWelcome.test.tsx`, `landingStats.test.ts`, e2e `crawl`, `axe` |
| `/login` | anonymous; signed-in → `?next=` (same-origin only) or home | AUTH-LOGIN-*, resend verification | same form ids (`#email`, `#password`), same submit | `login.test.tsx`, `loginReturnPath.test.ts`, e2e `smoke`, `session`, aria snapshot `login-*.aria.yml` |
| `/register` | anonymous | AUTH-REG-*, consent | same fields and consent | `registerVerify.test.tsx`, e2e `smoke` |
| `/forgot` | public | AUTH-RESET-* | same two-step flow | `forgotReset.test.tsx` |
| `/privacy`, `/terms` | public | LGL-* | same text | `legalPrivacy.test.tsx` |
| `/status` | public | STA-* | same probes | `statusPageLocalization.test.tsx` |
| `/maintenance` | public | MNT-* | same | e2e `crawl` |
| `*` | public | 404 | same | `routingTable.test.tsx` |
| `/student` | `student` | STU-HOME-*: greeting, prompt → tutor handoff, continue learning, quick actions (4 links), today's recommendation, progress snapshot, weak chips | same blocks, same targets; quick actions become a 2×2 grid on phones | `studentHome.test.tsx`, `progress.test.ts`, e2e `smoke`, `mobile` |
| `/student/learn` | `student` | LEARN-*: class picker 1–12, subject cards, progress, offline library | same controls | `learnEmptyState`, `learnProgressBar`, `learnTotalsFailure`, `learnStartError`, `offlineLibraryCopy` tests |
| `/student/learn/:subject/:chapter` | `student` | READ-*, ASK-*, PRAC-*: chapter content, bookmark (rollback), ask-in-chapter, practice, read-aloud, offline save | same | `learnBookmarkRollback`, `chapterAskA11y`, `practiceHub`, `ttsVoice`, `savedNotes` tests |
| `/student/tutor` | `student` | CHAT-*: subject switch, history search/rename/delete, new chat, prompt cards, strategy chips, composer (text, image attach, voice), SSE stream + stop, grounding badge, confidence label, source chips → evidence modal, rate, reteach, save note, regenerate, follow-up chips | same DOM order (the aria snapshot pins it); composer reflows on phones | `tutor*.test.tsx` (8 files), `sessionAndStream.test.ts`, `evidenceModal.test.tsx`, `voiceInput.test.tsx`, `historyUi.test.tsx`, `conversationChip.test.tsx`, e2e `smoke`, `keyboard`, aria snapshot `tutor-bn.aria.yml` |
| `/student/quiz` | `student` | QUIZ-*, PRAC-*: weak areas, chapter/revision/assigned tabs, start, runner, draft resume, result, reteach, explain | same | `quiz.test.tsx`, `quizHubFailure`, `revisionTab`, `revisionPanelStates`, `reteach`, `quizExplain`, `weakmatrix` |
| `/student/me` | `student` | ME-*: profile, logout / logout-all, streak + heatmap, saved notes, parent invite, learning prefs, AI memory toggle/clear, progress report, settings (language, theme, low data), data export, account deletion | same | `mePrefsAndMutations`, `meReport`, `dataExport`, `parentInviteCard`, `activityHeatmap`, `lowData` tests |
| `/teacher` | `teacher` | TCH-HOME-*: welcome, stats, quick create, AI insight, drafts | same | `teacherRedesign`, `teacherHomeDrafts` |
| `/teacher/create` | `teacher` | TCH-CREATE-*: 8 generators, lesson plan, question paper review | same | `createhub`, `lessonplan`, `qpapers`, `qpaperDownload`, `shorttest` |
| `/teacher/classes` | `teacher` | TCH-CLASS-*: classrooms, roster, bulk assign | same | `teacherClassrooms`, `bulkassign` |
| `/teacher/assessments` | `teacher` | TCH-ASSESS-* | same | `assessmentTabs` |
| `/teacher/analytics` | `teacher` | TCH-ANL-* | same | `analytics`, `analyticsWorkload` |
| `/teacher/profile` | `teacher` | TCH-PROF-*: default class (`bgpt_teacher_default_class`) | same | `teacherRedesign` |
| `/parent` | `parent` | PAR-*: link child by invite code, children table, chapter progress | same | `parentDashboard` |
| `/admin` | `admin` | ADM-*: AI quality, maintenance, counts, safety audit, feedback queue, schools + invites, content versions, user search, role change, impersonation | same | `admincenter`, `adminSearch`, `aiQualityStates`, `refusalaudit`, `supportops` |
| `/school` | `school_admin` | SCH-* | same | `schooldashboard`, `schoolSections` |

Shell features on every signed-in route (SHL-*): brand → home, student search combobox, PWA install,
notifications, teacher profile icon, language toggle (in-place re-render, never remount), theme toggle
(`aria-pressed`, persisted), sign out, student primary nav (5 links), teacher sidebar (5 + status),
staff sidebar (dashboard + status), offline banner, impersonation banner + exit, update banner, skip
link, consent re-confirmation, native back-button guard. Guards: `tutorChrome`, `notificationbell`,
`searchBox*`, `skipLink`, `languageSwitchPreservesState`, `keyboardContracts`, `mobileSurfaceGuard`,
`serviceWorkerUpdate`, `consentReconfirm`, `nativeBackButton`, `installPrompt`.

## 4. Key user flows

| Flow | Steps | Verified by |
|---|---|---|
| Sign in and land on role home | `/login` → submit → role home; `?next=` deep link survives | e2e `smoke`, `session`; `loginReturnPath.test.ts` |
| Ask the tutor and read a grounded answer | `/student/tutor` → type → send → SSE stream → sectioned answer → source chips → evidence dialog | e2e `smoke` (real API, mock provider), `keyboard` |
| Out-of-corpus refusal | tutor question with no evidence → fixed refusal copy, `grounded=false` | e2e `smoke` |
| Home prompt hand-off | `/student` prompt → `/student/tutor` with the question | `studentHome.test.tsx` |
| Take and finish a quiz | `/student/quiz` → start → answer → submit → result → reteach | `quiz.test.tsx`, e2e `w2-flows` |
| Read a chapter, bookmark, save offline | `/student/learn` → chapter → bookmark/offline | learn tests, `offlineStore.test.ts` |
| Parent links a child | student creates code on `/student/me` → parent enters it on `/parent` | e2e `smoke` |
| Teacher creates material | `/teacher/create` → generator → result | `createhub.test.tsx` |
| Admin finds a user and impersonates | `/admin` search → impersonate (ConfirmDialog reason) → banner → exit | `adminSearch.test.tsx`, `admincenter.test.tsx` |
| Switch language mid-task | any route → language toggle → strings change, state kept | `languageSwitchPreservesState.test.tsx` |
| Switch theme | toggle → `data-theme` + `bgpt_theme` + theme-color meta | `mobileSurfaceGuard.test.ts` |
| Offline | network off → offline banner; PWA shell under `vite preview` | e2e `offline-shell`, `offlinePage.test.ts` |

## 5. Persistence, API and realtime: frozen

- **Storage keys (unchanged, none added or renamed):** `bgpt_token`, `bgpt_admin_token_backup`,
  `bgpt_impersonating`, `bgpt_theme`, `bgpt_lang`, `bgpt-lowdata`, `bgpt_quiz_draft`,
  `bangla-gpt:last-quiz-result`, `bgpt_offline_owner`, `bgpt_teacher_default_class`, `fontScale`,
  `lastChapter`; IndexedDB in `apps/web/src/lib/offlineStore.ts`.
- **API:** `apps/web/src/api.ts` and `apps/web/src/lib/apiContract.ts` are out of scope and untouched.
  `apiContract.test.ts` checks the client against `apps/web/src/test/fixtures/openapi.json`.
- **Realtime/media:** SSE stream reader in `api.ts`; Web Speech in `apps/web/src/lib/voice.ts` and
  `VoiceButton.tsx`; chapter read-aloud in `LearnChapterPage.tsx`. All untouched.

## 6. Change boundary for this overhaul

Allowed: `apps/web/src/styles.css` (tokens and rules), presentational class names and wrappers in TSX
where needed, the theme colour wherever it is written down (`apps/web/index.html` meta,
`apps/web/src/lib/theme.ts` `THEME_META_COLORS`, `apps/web/public/offline.html`,
`apps/web/public/manifest.webmanifest` `background_color`), and docs under `docs/frontend-overhaul/`.
Not touched: `api.ts`, `AuthContext.tsx`, `apps/web/src/lib/` logic, `i18n.ts` strings, routes,
guards, tests' assertions (a test changes only if it pins a value this overhaul deliberately moves,
and then the change is recorded in `CHANGELOG.md`), backend, CI, coverage thresholds, root
`CHANGELOG.md`.

What actually moved inside that boundary (each recorded in `CHANGELOG.md`):

- `AITutorPage.tsx`: `<TutorHistory>` moved from above the chat card to below it, and the `<main>`
  gained the `tutor-main` class. Same props, same handlers.
- **One behaviour addition, made because the move above needed it** (final devil's-advocate gate,
  `DESIGN_SPEC.md` §2): on phones the history now sits below the card, so `loadConversation` calls
  `revealIfAbove(".chat-card")`, which scrolls the card back into view only when its top is above the
  viewport (instantly under reduced motion). It is the one new function in `apps/web/src/lib/`
  (`motion.ts`, beside `prefersReducedMotion`, with `scrollBehavior()`, which the thread's existing
  auto-scroll now shares, same behaviour). Data, API calls, state and focus are unchanged. Unit test
  `src/test/motionScroll.test.ts`; e2e `mobile.spec.ts`. The page shrank to 711 lines and its
  ratchet ceiling drops from 713 to 711 (`pageSizeRatchet.test.ts`), as the ratchet requires.
- New e2e tests, no existing assertion changed: `mobile.spec.ts` (history reveal and the composer
  above the nav after an answer, 360 × 800) and `reflow.spec.ts` (a 320 × 256 window keeps the
  student nav).
- `TutorHistory.tsx`: its fragment became `<div className="tutor-side">` (a generic element, absent
  from the accessibility tree).
- `TutorThread.tsx`: an assistant bubble gets the `grounded` class when `m.grounded` is true. Every
  refusal path in `apps/api/src/bangla_gpt_api/services/tutor.py` returns `grounded=False`, so the
  class never lands on a refusal. Line count unchanged (297, the ceiling).
- `mobileSurfaceGuard.test.ts`: the dark theme-color literal it pins (`#12140e` → `#0f1713`).
- `e2e/__screenshots__/screen-reader.spec.ts/tutor-bn.aria.yml`: the two history-search lines moved
  after the composer, which is the DOM move above. No node added, removed or renamed.

## 7. Pre-existing defects found at baseline

Recorded in `CURRENT_UX_AUDIT.md` §4, kept discoverable, not silently changed.
