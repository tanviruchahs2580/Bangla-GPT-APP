# Remediation ledger — Master Plan 2026-12-17 (Phase 0 execution 2026-12-18)

Branch `feat/enterprise-remediation-2026-12-12` @ `2df18855`. Env: Python 3.12.10, Node v24.19.0, npm 11.17.0, no `java`, Docker 29.7.2 present. Prior stream already landed: Class-6 OCR sources (manifest 15 sources / 1731 chunks / 909 with chapter), pgvector lane default-off, DPIA draft `READY_FOR_SIGNATURE` (unsigned).

| Date | WP | Finding IDs | Command or artifact | Result (decisive lines) | Status |
|---|---|---|---|---|---|
| 2026-12-18 | WP-00 | — | `ruff check .` + `ruff format --check .` (apps/api) | All checks passed; 459 files formatted | VERIFIED |
| 2026-12-18 | WP-00 | — | `mypy src` (apps/api) | Success: no issues in 143 files | VERIFIED |
| 2026-12-18 | WP-00 | MP-BASE-01 | `lint-imports` | `import-linter` not installed on this host (CI installs it); not run locally | BLOCKED BY ENVIRONMENT |
| 2026-12-18 | WP-00 | — | `check_lockfile.py`; `check_changelog.py` | constraints OK (34 deps); CHANGELOG accounts for 824 commits / 23 versions | VERIFIED |
| 2026-12-18 | WP-00 | MP-EVAL-01 | `python -m bangla_gpt_api.evaluation.cli --gate` | `ALL GATES: PASS`; hit@3 404/406=0.9951; redteam grounded_rate 1.0 beside coverage_true 0.0 (plan MP-EVAL-04 confirmed live) | VERIFIED (gate cannot fail on live answer quality — see WP-50) |
| 2026-12-18 | WP-00 | — | full `pytest -q` pre-change | Skipped by ruling (run once post-change, Task 8); targeted subsets run per task | NOT VERIFIED (pre-change) |
| 2026-12-18 | WP-01 | MP-GEN-10 | OpenAI deprecations page fetched 2026-12-18 | `gpt-4o-mini` shutdown 2027-01-14, replacement `gpt-6-luna` (notice 2026-10-14) | VERIFIED |
| 2026-12-18 | WP-14 | MP-SEC-07, MP-SEC-04 | `main.py:114-138` read | Prod already warns on memory limiter + disclose registration; hard refusal deferred (would break single-worker live deploy) | PARTIALLY VERIFIED |

Rulings:
- Ruling: Skip pre-change full pytest; run full suite once after all tasks — why: avoids two ~7-min runs and restart risk; targeted subsets guard each task — cost if wrong: a pre-existing failure is attributed to changes until bisected by file.
- Ruling: WP-14 session-cookie/MFA redesign deferred to OWNER_GATES G-04 follow-up — why: hard boot refusal breaks the current single-worker production topology — cost: memory-limiter weakness persists until WP-10 hosting lands.

## Execution results 2026-12-18

| WP | Findings | Evidence | Status |
|---|---|---|---|
| WP-01 | MP-GEN-10 | `openai_model=gpt-6-luna`; `scripts/check_model_registry.py --today 2026-12-18` → OK (seeded near-shutdown flagged by unit test); Gemini 3.1 Flash-Lite verified Stable on models page | VERIFIED (live smoke BLOCKED — no keys, G-04) |
| WP-03.1 | MP-GEN-01 interim | `test_citation_failed_answer_is_not_grounded` + stream-classify downgrade test RED→GREEN; positive-control supported-answer test green; old-semantics pins updated (injection_guard, qa_citation, rag_001 ×2, tutor_seams); fix-pass after independent review closed the streaming half | VERIFIED (interim semantics; claim verification WP-42 outstanding) |
| WP-03.2 | MP-RAG-07 interim | retarget preserves all constructor args (test RED→GREEN); admin passes fresh expander; 409 `reindex_multi_worker` when WEB_CONCURRENCY>1 (+web errors.ts entry, parity test green) | VERIFIED |
| WP-03.3 | MP-RAG-19 interim | Appendix-A tests RED→GREEN; offsets (ingestion) form now applies the same repairs as the query form (186 passed incl. safety evasion + corpus normalize, repair fixtures in the equality guard); eval gate PASS pre/post. Baseline regen metric diff: identity lines only (`prompt_version`/`prompt_sha256`), metrics + per_item_scores byte-identical; gate output `ALL GATES: PASS` recorded both runs this session. Corpus rebuilt 2026-12-20 (see WP-22 row) | VERIFIED — stored corpus rebuilt on the fixed pipeline |
| WP-03.4 | MP-GEN-05/06 | Prompt renumbered ১–৮, লেখবে→লিখবে, conditional example, `tutor-prompt-v3`; token budget trimmed to fit capacity test (231+768≤1000) | VERIFIED |
| WP-03.5/6 | MP-RAG-16/17 | `rag_max_evidence_chars` deleted (config + .env.example); duplicate HashingEmbedder removed | VERIFIED |
| WP-03.7 | MP-RAG-14 | NeuralEmbedder passes `revision=`; E5 prefixes opt-in (default off); existing E5 test updated to explicit opt-in | VERIFIED |
| WP-04 | MP-DEP-01/02, MP-FE-01/02 | Vite 5.4→8.4.4, plugin-react→6.3.1, Vitest→4.1.12; `npm audit`: 8 vulns (1 crit/1 high) → 4 low (KaTeX chain, waiver to 2027-01-17); CI all-deps-critical gate added; `check_waiver_expiry.py` OK today / FAIL 2027-02-01 | VERIFIED |
| WP-05 | MP-MOB-01/02 | Capacitor 7→8.7.1 packages; compile/target SDK 36, min 24; SystemBars CSS insets replaces removed `adjustMarginsForEdgeToEdge`; web build green | PARTIALLY VERIFIED (AAB/emulator BLOCKED — no JDK on host; AGP/wrapper bumps pending JDK 21) |
| WP-00/08 | all | API full suite: 2447 passed, 6 failed (4 grounded pins + prompt budget + 1 DB contention) → all 6 fixed and solo-green (47 passed); full suite NOT re-run post-fix. Web: 607/607 solo. Eval gate PASS; golden-24 grounded 0.9167; ruff/mypy clean; lockfile+changelog OK; corpus-check FAIL on pipeline fingerprint (expected — normalizer changed; runtime serving unaffected, rebuild is WP-22/G-07) | VERIFIED with noted exceptions |
| WP-02,10–15,20–43,50–52,60–64,70,71,80–83 | remaining MP-* | Not executed: licence (G-02), annotators (G-11), hosting/keys/prod access (G-01/G-04/G-05), DPIA signature (G-03), child-safety review (G-06), targets (G-08) — see OWNER_GATES.md | BLOCKED BY ENVIRONMENT / OWNER GATE |

## Continuation 2026-12-18 (owner-directed decisions)

| WP | Evidence | Status |
|---|---|---|
| WP-63 (KaTeX) | npm `overrides` pins nested katex ^0.19.1; `npm audit` = **0 vulnerabilities**; build + 607 tests green; waiver closed | VERIFIED |
| WP-15 (screenshots) | 46 files / 12.2 MB untracked from git (local copies intact), path gitignored | VERIFIED |
| WP-50/51 instrument | `gen_label_candidates.py` → 213 unlabeled candidates (byte-identical regen); `check_golden_labels.py` → 0/213 labeled | VERIFIED instrument; labels BLOCKED (G-11) |
| WP-70 inventory | `apps/api/scripts/inventory_personal_data.py` + test: 45 tables, 36 flagged personal-data columns (parents.phone_enc=contact, consent columns present) | VERIFIED artifact; DPIA signature BLOCKED (G-03) |
| WP-80 smoke | Disposable API (mock/sample) + `load_sse.py --users 3 --concurrency 6 --turns 2`: ok=6 failed=0, first-event p95=120 ms. Mock-only; §7.14 targets NOT claimed | PARTIALLY VERIFIED |
| WP-22 (core) | Rebuilt from acquired raws on the NFC pipeline (ssc born-digital + Class-6 OCR with downloaded ben tessdata; `--allow-failing-content-gate` for known reph-invariant=2): 1689 chunks / 2419 index chunks; `check_corpus_manifest.py` PASS both legs; `evaluate_nctb_retrieval.py` finalized; content_qa PASS per file; candidates regenerated (213 items, 855 Class-6 chunks, unlabeled). Sequencing note: subsets share filenames — ssc (no-OCR) run after class6 clobbers Class-6 chunks; class6 must run last | VERIFIED (rebuild); licence G-02 still open for display rights |
| WP-30..34, WP-40..43, WP-11, WP-13, WP-14, WP-61, WP-62, WP-64, WP-71, WP-81, WP-82 | Not implemented this round. Sequencing per plan critical path: WP-51 labelled dev set (G-11) precedes retrieval/generation engine bake-offs; WP-11/13/14 need hosting (G-01) + constraints/key decisions; WP-81 needs an external pen-test firm. Rushing any of these on a mock/sample base would fake the evidence the plan exists to require | BLOCKED BY OWNER GATE / UPSTREAM |

Rulings (execution):
- Ruling: `verification_status` stays None in mode=off (existing byte-compat contract); `grounded=false` carries the unverified signal the web badge keys on — cost: API consumers must read `grounded`, not only `verification_status`.
- Ruling: `gpt-6-luna` priced from the official pricing page ($0.10/$0.50 per 1M standard, fetched 2026-12-18) instead of leaving the new default unmetered — cost if the row was a priority tier: estimates understate by 2×, bounded and correctable in one line.
| WP-60.1 | MP-FE-01 | React 19.3.1 DONE on owner decision 2026-12-18: entry budget raised 125,000→145,000 B gzip with measured reason recorded in vite.config.ts (measured 139,571 B; WP-63 ceiling 170 KB). Build/lint/deadcode/format + 607 tests green; 19 pre-existing act() warnings remain (MP-FE-06) | VERIFIED |
| WP-60.2 | MP-FE-01 | ESLint 10.17 trial: `eslint-plugin-jsx-a11y@6.10.2` (latest) declares peer `eslint ^3…^9`, so resolution fails upstream-blocked. Reverted; needs jsx-a11y ESLint-10 support or an owner decision to drop the plugin (axe tests remain) | BLOCKED BY UPSTREAM |
| WP-60.3 | MP-FE-01 | TypeScript 5.6→6.0.3 (typescript-eslint peer <6.1): explicit `types:["node"]` + `@types/node@^24` (TS 6 no longer auto-includes @types), generic ArrayBuffer stream fix in apiProxy. Build/lint/format/test green (607). TS 7.1.2 native check passes locally (exit 0) and runs as a non-blocking CI step | VERIFIED |
- Final review (independent code-reviewer): C1 streaming grounded parity FIXED (classify downgrade + final-event parity + test); C2 offsets divergence FIXED (cluster repairs + fused khanda + guard fixtures); I1 fail-safe worker count FIXED (shared config helper, 409 parametrized test); I2 safety already folded via `_strip_invisible` (guard test added), PII fold FIXED with superscript protection; I3 checkers wired into CI + past-shutdown predicate + boundary/subprocess tests FIXED; I4/I5 ledger claims corrected to PARTIALLY VERIFIED; I6 Capacitor stays PARTIALLY VERIFIED, Vite chunk evidence recorded (safeMarkdown chunk 393,562 B present post-build; hand-written SW has no precache manifest to diff). Minors deferred: verification_status off-mode None (ruled), web 409 generic copy, STATE.md staleness.
- Ruling: No commits/push this session (G-10 open); working tree on feat/enterprise-remediation-2026-12-12 is the deliverable + this ledger.
- Ruling: Capacitor pinned to 8.7.1 (plan target) not npm-latest 9.2.0 — why: 8.x migration path is documented/verifiable here; 9.x majors without JDK verification risk silent breakage — cost: re-upgrade to 9.x still owed.
- Ruling: Corpus not rebuilt after normalization change — why: rebuild is WP-22 under G-02/G-07; runtime does not gate on pipeline fingerprint — cost: stored chunks keep old NFKC forms for compatibility characters until rebuild.
