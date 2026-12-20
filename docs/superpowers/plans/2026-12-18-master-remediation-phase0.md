# Master Remediation Phase 0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close every Phase-0 code defect in the Master Remediation Plan that is completable on this machine without production access, licences, or human annotators — WP-01, WP-03, WP-04, WP-05 (config), WP-00 baseline — and record every remaining WP as `VERIFIED` evidence, owner-gated memo, or `BLOCKED` with its missing input named.

**Architecture:** Smallest-change fixes on the existing branches/paths, each red→green, behind existing gates. No engine replacement, no async rewrite, no lockfile-regeneration beyond `npm` version bumps this plan authorises, no baseline regeneration without a metric diff (WP-03 step 3 / G-07). Gated phases (WP-02, WP-10–WP-15, WP-20–WP-83) get decision memos in the ledger, not rushed code.

**Tech Stack:** Python 3.12.10, FastAPI/SQLAlchemy 2 sync (unchanged), Node 24.19.0/npm 11.17.0, Vite 8.4.4, @vitejs/plugin-react 6.3.1, Vitest 4.1.x, Capacitor 8.7.1, targetSdk/compileSdk 36.

**Spec:** `C:/Users/DST/Downloads/Bangla_GPT_Master_Remediation_Plan.md` v1.0 (2026-12-17). Branch `feat/enterprise-remediation-2026-12-12` @ `2df18855` already carries earlier remediation (Class-6 OCR sources, pgvector lane default-off, DPIA `READY_FOR_SIGNATURE` unsigned); line numbers below were re-verified on this HEAD, not copied from the plan's `9c60604`.

## Global Constraints

- Evidence rule (plan §9.3): every PASS cites a command + exit code + decisive lines in `docs/remediation/LEDGER.md`; blocked never becomes PASS.
- One major upgrade per PR-equivalent commit; WP-04 (Vite) and WP-05 (Capacitor) are separate commits, each independently green or reverted.
- Never lower coverage ratchets, never relax a grounding/eval threshold to pass, never edit pinned helplines (১৬২৬৩/৯৯৯ untouched; ১০৯৮ is WP-43/G-06, out of scope here).
- `apps/api/constraints.txt` untouched (WP-12 `uv` migration deferred to its own reviewed change).
- Prompt change bumps `PROMPT_VERSION` and `PROMPT_SHA256` together; tests assert behaviour + rendered snapshot, not old numbering (MP-GEN-05).
- Bangla normalization: NFC + zero-width strip + Appendix-A repairs; superscripts/subscripts/fractions preserved (MP-RAG-19). Public name `normalize_nfkc` is kept as an alias to avoid churn; its docstring states the new contract.
- Owner pre-approval (2026-12-18, this session): push only to `remediation/*` draft PRs is *recorded as requested* in the ledger; no push is performed in-session without a fresh `git status` review. G-07 re-baseline only with full metric diff attached.

## Review Focus

- A student question containing `CO₂`, `x²`, `½` must reach the model and the evidence view unchanged (MP-RAG-19 tests, Task 3).
- An answer failing citation check must never render with the grounded badge (TutorThread keys off `grounded`; Task 2 tests + web test in Task 6).
- A multi-worker production deploy must refuse hot-reindex loudly (409) instead of silently serving stale corpora (Task 2).
- Vite 8/Rolldown must not silently drop KaTeX/markdown chunks or break the service-worker precache list (Task 6 build + existing web tests).
- Capacitor 8 without a local Java toolchain must not be reported as Android-verified (Task 7 records `BLOCKED BY ENVIRONMENT`).

---

### Task 1: WP-00 baseline ledger

**Files:**
- Create: `docs/remediation/LEDGER.md`
- Create: `docs/remediation/OWNER_GATES.md`

**Interfaces:**
- Consumes: §2 check table of the spec.
- Produces: ledger rows other tasks append to; gate memos G-01…G-12 with recommended defaults.

- [ ] **Step 1:** Run fast gates: `ruff check`, `ruff format --check`, `mypy src`, `lint-imports`, `check_lockfile.py`, `check_changelog.py` (from `apps/api` / repo root per AGENTS §12).
- [ ] **Step 2:** Run `python -m bangla_gpt_api.evaluation.cli --gate` and `python scripts/evaluate_golden.py`; record strata and the `UNVERIFIED-LIVE` line verbatim.
- [ ] **Step 3:** Run full `pytest -q` and web `npm test` + `npm run build` in background/long-timeout shell calls; record counts. Any failure maps to an MP finding or a new `MP-BASE-*` row.
- [ ] **Step 4:** Write `LEDGER.md` (one row per check) and `OWNER_GATES.md` (G-01…G-12: decision, recommended default from spec §11, waiting WPs, `BLOCKED` reason where the input does not exist on this machine).

### Task 2: WP-03 items 1–2 + 7 — grounded semantics, reindex correctness, neural pins

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/services/tutor.py` (`_verification_status` ~529, `retarget_index` ~628, ask path ~1606–1653, stream path ~1933–1956)
- Modify: `apps/api/src/bangla_gpt_api/routers/admin.py:566-598`
- Modify: `apps/api/src/bangla_gpt_api/retrieval/neural_embedder.py:41-75`
- Test: `apps/api/tests/test_mp_phase0.py` (new; grounded/reindex/neural cases consolidated there), extend reindex/neural tests

**Interfaces:**
- Produces: `grounded = (not refused) and citation_ok` everywhere an answer is returned; `retarget_index` copies *every* constructor arg (incl. `min_score`, `neighbor_expander`, `evidence_verification_mode`, `trace_store`, `max_concurrent_generations`, `generation_queue_timeout`); `NeuralEmbedder(..., revision=..., query_prefix=..., document_prefix=...)` with `SentenceTransformer(model_id, revision=revision or None)`.

- [ ] **Step 1:** Write failing tests: (a) citation-failed answer ⇒ `grounded is False` and `verification_status == "unverified"` (or `unverified:<reason>`); (b) `retarget_index` preserves all constructor fields (construct with non-defaults, retarget, compare); (c) neural backend receives `revision=` and custom prefixes are used/omitted per flag.
- [ ] **Step 2:** Run them; confirm red for the right reasons.
- [ ] **Step 3:** Implement: frozen-config copy in `retarget_index` (pass every stored arg explicitly); `admin_reindex` passes the freshly built `_neighbor_expander` and returns `409` with rolling-restart instructions when `_worker_count(settings) > 1` (reuse `main.py` helper semantics); neural loader passes `revision`.
- [ ] **Step 4:** Run new tests + `test_rag_v5.py`, tutor/admin test subsets; confirm green. Update tests that pinned `grounded=not refused`.

### Task 3: WP-03 item 3 — NFC normalization (MP-RAG-19 interim)

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/retrieval/normalize.py` (`normalize_nfkc`, `normalize_with_offsets`)
- Modify: `apps/api/src/bangla_gpt_api/nctb/normalize.py` (docstring only if it delegates — verify it calls the shared fn)
- Test: `apps/api/tests/test_mp_normalize_appendix_a.py` (new)

**Interfaces:**
- Produces: `normalize_nfkc(text)` = NFC + `strip_zero_width` + khanda-ta (U+09A4 U+09CD U+200D → U+09CE) + nukta-order repair (vowel-sign before U+09BC moves after it) + NFC again. `normalize_with_offsets` cluster step uses NFC. Name retained; docstring corrected.

- [ ] **Step 1:** Write Appendix-A vector tests (ostat rows 1–10 incl. `CO₂ ও H₂O`, `x² + y² = r²`, `½ অংশ`, U+2060 case, `৮ম শ্রেণি` unchanged) + offset-map sanity test.
- [ ] **Step 2:** Run; confirm red (compatibility decomposition reproduces).
- [ ] **Step 3:** Implement minimally in the two functions; keep `ZERO_WIDTH_CHARS`, `BENGALI_DIGITS`, offset contract.
- [ ] **Step 4:** Run new tests + `test_w2_corpus_normalize.py`, `test_safety_evasion_hardening.py`. Run eval gate; if it regresses >2pp, stop and record for G-07 with metric diff — do not regenerate baseline silently.

### Task 4: WP-03 items 4–6 — prompt hotfix, dead setting, duplicate embedder

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/services/tutor.py:216-253` (renumber ১–৮ in order, `লেখবে`→`লিখবে` ×2, conditional example, `PROMPT_VERSION = "tutor-prompt-v3"`)
- Modify: `apps/api/src/bangla_gpt_api/config.py:220` (delete `rag_max_evidence_chars`), `.env.example` (root) row if present
- Modify: `apps/api/src/bangla_gpt_api/retrieval/embedding.py:267-270` (single construction)
- Test: update numbering-pinning tests (`test_qa_image_prompt.py`, `test_safety_v2.py`, `test_eval_binding.py`); add snapshot assertion in new test file from Task 2

- [ ] **Step 1:** Write failing tests: rules appear in order ১..৮; no `লেখবে`; example section conditional wording present; `PROMPT_VERSION == "tutor-prompt-v3"`; `Settings` has no `rag_max_evidence_chars`.
- [ ] **Step 2:** Run; confirm red.
- [ ] **Step 3:** Implement; bump version; delete setting + env row; dedupe constructor.
- [ ] **Step 4:** Run prompt/tutor/embedder subsets + `test_env_parity.py`/`test_env_example.py`.

### Task 5: WP-01 — model registry + OpenAI default

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/config.py:128` (`openai_model = "gpt-6-luna"`), `apps/api/src/bangla_gpt_api/services/costs.py:42` (add `gpt-6-luna` pricing row; keep `gpt-4o-mini` row for historical logs), `.env.example` (root) if it pins the old name
- Create: `apps/api/src/bangla_gpt_api/model_registry.py` (`MODEL_REGISTRY: tuple[ModelEntry, ...]`, `shutdown_within(days, today) -> list[ModelEntry]`)
- Create: `apps/api/scripts/check_model_registry.py` (exit 1 if any *configured default* shuts down within 60 days of `--today` or `--date` override for tests)
- Test: `apps/api/tests/test_mp_phase0.py` (registry cases: seeded near-shutdown entry fails; current defaults pass; `gpt-4o-mini` entry records 2027-01-14 → `gpt-6-luna`, source URL + verified-on 2026-12-18)

- [ ] **Step 1:** Write failing registry tests.
- [ ] **Step 2:** Run; confirm red.
- [ ] **Step 3:** Implement registry + checker; bump default; record providers-in-use as `BLOCKED BY ENVIRONMENT` (no keys on this machine) in ledger.
- [ ] **Step 4:** Run checker + config/provider subsets.

### Task 6: WP-04 — Vite 8 + audit cleanup + waiver expiry

**Files:**
- Modify: `apps/web/package.json` (`vite ^8.4.4`, `@vitejs/plugin-react ^6.3.1`, `vitest ^4.1.12` floor), `apps/web/package-lock.json` (via `npm install`)
- Modify: `.github/workflows/ci.yml:538-539` (add all-deps critical gate alongside prod high gate)
- Modify: `docs/dependency_waivers.md` (delete expired 2026-11-15 rows closed by the upgrade; remaining rows expiry ≤30 days)
- Create: `apps/api/scripts/check_waiver_expiry.py` + test if a docs-check harness exists, else a focused pytest parsing the table

- [ ] **Step 1:** `npm install -D vite@^8.4.4 @vitejs/plugin-react@^6.3.1 vitest@^4.1.12`; `npm audit` before/after recorded.
- [ ] **Step 2:** `npm run build`, `npm test`, `npm run lint`, `npm run deadcode`; fix only breakage caused by the bump (Rolldown/oxc config conversion per Vite migration guide).
- [ ] **Step 3:** Wire CI gates + waiver cleanup + expiry check test.
- [ ] **Step 4:** Confirm `npm audit` 0 critical / 0 high or record each survivor with owner-decision row.

### Task 7: WP-05 (config) — Capacitor 8 + SDK 36

**Files:**
- Modify: `apps/web/package.json` (`@capacitor/* ^8.7.1`), `apps/web/android/variables.gradle` (`compileSdkVersion=36`, `targetSdkVersion=36`, `minSdkVersion=24` per Capacitor 8 guide)
- Modify: `apps/web/capacitor.config.ts` (SystemBars plugin config if status-bar plugin is used; verify actual usage first — unused legacy plugin removal only if `grep` shows no imports)

- [ ] **Step 1:** `npm install` Capacitor 8 packages; run `npx cap migrate android` if available non-interactively, else hand-apply guide steps and record which.
- [ ] **Step 2:** `npm run build` + web tests green; `grep` proves no `targetSdkVersion = 35` remains.
- [ ] **Step 3:** Record AAB/emulator as `BLOCKED BY ENVIRONMENT` (no `java` on this host — verified) with the exact CI command (`android-release.yml`) left for owner-approved run. Do not claim MP-MOB-01 closed.

### Task 8: Final verification + report

- [ ] **Step 1:** Re-run §12 gates (API subset that is fast + full pytest if time allows, web build/test, eval gate, corpus-check, lockfile/changelog checks). Append every result to `LEDGER.md`.
- [ ] **Step 2:** Write final report in chat per spec §10.3 (verdict, per-WP status, defect table for touched MP findings, known limitations split by cause). Release decision stays 🔴 while any P0 remains open (corpus licence WP-20, DPIA signature WP-70, prod hosting WP-02/WP-10).

## Self-review

- Spec coverage: WP-00/01/03/04/05 have tasks; WP-02/10–15/20–83 are covered by Task 1 memos + Task 8 blocked rows (no silent omission). WP-14 safe subset is judged during Task 2 recon of `main.py` boot guards; anything beyond a one-line guard is deferred to its memo.
- Step scan: each step names an exact file/signature/command; no TBDs remain except Task 6 Step 2's breakage-fix (bounded by "only bump-caused breakage").
- Type consistency: `normalize_nfkc` name retained; `MODEL_REGISTRY`/`shutdown_within` defined once in Task 5 and used by its checker/test only.
- Review Focus: each of the five lines maps to Tasks 2/3/6/7 tests or explicit BLOCKED records.
- Proportion: plan ≈ 1 page per task; code bodies omitted where signatures + tests determine them.
