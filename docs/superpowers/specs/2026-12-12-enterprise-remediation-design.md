# Bangla GPT — Enterprise Remediation Design (2026-12-12)

Source review: the 2026-12-12 architecture/RAG review of `main` @ `682ab2d8`.
This design was verified against the working tree at the same commit, not by
trusting the review. Where the review and the tree disagree, the tree wins and
the disagreement is recorded in §3.

## 1. Intent and why

Bangla GPT's software infrastructure (auth, tenancy, teacher/school workflows,
teacher-reviewed content pipeline, CI gates) is materially more mature than
its NCTB knowledge infrastructure and answer-verification evidence. The goal
of this remediation is to close that gap in the order the evidence demands —
corpus provenance and rights first, human-reviewed evaluation second, serving
infrastructure third — without breaking any existing feature, API contract,
or the serving default (`hybrid`: BM25 ∥ HashingEmbedder, RRF k=60, lexical
rerank, grounding gate, top-3).

## 2. Approaches considered

| Approach | Sketch | Verdict |
|---|---|---|
| A. Document-only audit | Report + plan, no code | Rejected: leaves the two cheapest verified defects (stale API counts, unguarded contract drift) unfixed and gives the next engineer nothing executable. |
| **B. Verified tooling slice now, owner gates phased (picked)** | Generate the API contract from the served OpenAPI; fix stale counts from that generation; add a source-registry checker that makes corpus blockers machine-visible; keep every serving default byte-identical. Owner-blocked items (textbook, labels, host, DPIA signature) become named gates with one next action each. | **Picked.** Zero behaviour change by construction, every claim reproducible by a command, and each later phase has an executable prerequisite already landed. |
| C. Big-bang modernisation | Wire pgvector serving + neural embedder + cross-encoder now, swap stacks where fashionable | Rejected: violates project gates (embedder change is manifest-breaking; baseline regeneration is a separate reviewed act; `enforce` is boot-guarded), needs a production Postgres host and human labels that do not exist yet, and would put unaudited semantic claims in front of children. |

The user pre-approved execution without approval round-trips, so this design
proceeds directly to the implementation plan (`docs/superpowers/plans/2026-12-12-enterprise-remediation.md`).

## 3. Verification of the review against the tree (2026-12-12)

Reproduced by command on `main` @ `682ab2d8`:

- Source route declarations: **141** across the 12 registered routers in
  `apps/api/src/bangla_gpt_api/routers/__init__.py:31-44`
  (teacher_content 19, school 17, learn 15, parent 14, auth 13, tutor 13,
  admin 11, assessment 11, workspace 9, users 7, teacher 6, system 6).
- Literal router-local paths: **122**.
- Authoritative served contract (`create_app(...).openapi()`, via
  `apps/api/scripts/export_openapi_types.py`): **121 paths / 140 operations**,
  byte-identical to the committed fixture
  `apps/web/src/test/fixtures/openapi.json`.
- `apps/api/README.md:13` still claims 116/134; `docs/API.md` hand-documents
  ~30 operations and self-declares it is not generated.
- DB: 45 tables (`__tablename__` count), 40 Alembic migrations,
  268 API test files at baseline (`find`-equivalent count; `AGENTS.md` says
  267 — stale; this slice adds 2 → 270).

### Corrections to the review (review understated or misstated these)

1. **Verification `enforce` does not block.** `services/tutor.py:529-538`
   treats `shadow` and `enforce` identically (status recorded, answer never
   blocked). `enforce` today is only a boot guard
   (`main.py:89-100`, `config.py:204-205`). The gap is larger than "not yet
   calibrated": the blocking behaviour itself is unimplemented.
2. **Generation `retired` state is never assigned.** It exists in
   `_ALLOWED_STATES` (`retrieval/generation.py:38`) and docstrings only.
3. **Per-stage latency/TTFT monitoring already exists** —
   `evaluation/observability.py:46-54` (`rewrite/retrieval/gate/generate/ttft/total`
   histogram), wired in `services/tutor.py` (`stage_ms`, `first_token_ms`),
   plus `evaluation/latency_report.py` offline decomposition. The review's
   "add TTFT monitoring" item is partially already done; what remains is
   alerting/load evidence, not instrumentation.
4. **Rights text exists but only in the acquisition ledger.** All 9 lines of
   `data/nctb/manifests/acquisition_manifest.jsonl` carry `license_notes`;
   `corpus_manifest.json` and `quality_report.json` carry no rights fields.
   Storage/index/display rights are not differentiated anywhere.
5. **Two unsigned DPIA drafts exist**
   (`docs/privacy/DPIA_BANGLA_GPT_DRAFT.md`,
   `docs/security/DPIA.md`), neither approved or signed. "No DPIA" is correct
   about approval, stale about existence — and having two drafts is itself a
   governance defect to resolve.
6. **Chapter extraction quality is worse than the review states.**
   `chapter_coverage` is 0.0 for secondary Bangla and English, and ≤0.40 for
   every other source; only 163/847 source chunks carry a chapter
   (`corpus_manifest.json` totals).
7. **The English source is mislabelled** `language: "bn"` in the acquisition
   ledger despite a Bangla-char ratio of 0.0376.
8. **Internal doc contradictions:** the rag-v5 set disagrees with itself on
   whether class metadata comes from covers or level-range fallback
   (`staging-retrieval-report.md` vs `baseline-audit.md` /
   `NCTB_DATA_PIPELINE.md:201-205`); the pipeline snapshot table is stale for
   3 sources against its own JSONs.

## 4. Blocker register (verified)

### P0 — product-correctness / enterprise-trust blockers

| ID | Blocker | Evidence | Unblocked by |
|---|---|---|---|
| B1 | No approved Class 6 textbook; served corpus is 9 curriculum documents (5 secondary 2012, 4 HSC edition UNKNOWN), not class textbooks | `NCTB_DATA_PIPELINE.md:36-40`; rag-v5 `BLOCKED_SOURCE_OR_RIGHTS` | Owner delivers approved Class 6 `.docx` (manual action) |
| B2 | Source rights not differentiated (store/index/display); HSC edition `UNKNOWN`; English `language: "bn"` mislabel | `acquisition_manifest.jsonl` (license_notes only); `corpus_manifest.json:4-8,40-41` | Owner/legal records per-use rights in registry; checker in this slice surfaces missing/placeholder rights text (the differentiated store/index/display record itself remains an owner artefact to create) |
| B3 | Chapter/section metadata largely absent (coverage 0.0–0.40) → heading-aware retrieval and citations rest on partial metadata | `corpus_manifest.json` per-source `chapter_coverage` | Extraction QA improvement after B1 (needs real textbook TOC) |
| B4 | CI golden gate binds to bundled sample (427 items / 78 chunks), not the served corpus; nightly real-corpus eval skips when corpus absent | `apps/api/eval/baseline_v3.json` identity `bundled_sample`; `.github/workflows/retrieval-eval.yml:108-114` | Corpus-bound golden-v4 + artifact provisioning (Phase 3) |
| B5 | Claim-level verification: `enforce` non-blocking, uncalibrated, no false-accept/false-refuse rates | `services/tutor.py:529-538`; rag-v5 evidence-verification doc | Human-labelled calibration set (B6) + blocking implementation (Phase 2) |
| B6 | No teacher-reviewed labels → embedder/reranker selection cannot be evidence-based (`BLOCKED_OWNER_DATA`) | rag-v5 final report §4 | Owner commissions Bangla educator labelling |
| B7 | DPIA unsigned (two competing drafts) for a children's-data product | `docs/privacy/DPIA_BANGLA_GPT_DRAFT.md`, `docs/security/DPIA.md` | Data controller/DPO picks one draft, signs |
| B8 | API contract drift (README 116/134 vs served 121/140; `docs/API.md` ~30 ops hand-written) | `apps/api/README.md:13,57-59` | **This slice**: generated inventory + drift test + count fix |

### P1 — scaling/serving evolution blockers

| ID | Blocker | Evidence |
|---|---|---|
| B9 | pgvector store + generation lifecycle exist but are not the serving lane; BM25 artifact not persisted; per-worker in-memory rebuild (~34s @1,598 chunks, 2026-11-13 artifact, machine-dependent); `retired` transition unimplemented | `retrieval/generation.py:18-20,38`; `initialize/dependencies.py:498-501`; `data/nctb/retrieval_eval.json` |
| B10 | HashingEmbedder ≠ semantic retrieval (staging probe: dense subject-routing Hit@3 44.4% vs BM25 77.8%, small provisional sample) | `docs/engineering/rag-v5/staging-retrieval-report.md` |
| B11 | Live production runs single-host SQLite; Postgres verified in CI/staging only; rollback path documented but unexercised end-to-end | `docs/runbook.md` §7 (per project `AGENTS.md` §15) |
| B12 | Cross-encoder implemented but dormant — correctly gated; needs ablation evidence before activation | `retrieval/reranker.py:141`; `config.py:227` |

### P2 — hygiene

- B13: `markdownlint` config exists, no job invokes it (19 findings in 4 files) — known gap, fixing is its own change.
- B14: Stale counts/wording in `AGENTS.md` (267 tests), rag-v5 class-metadata contradiction, pipeline snapshot drift for 3 sources.

## 5. Target architecture (evolution, not rewrite)

Constraints honoured: FastAPI + SQLAlchemy 2 **sync** (no async sessions),
import-linter contracts, plain CSS + React Query only, Node 24 / Python ≥3.11
pins, hash-pinned `constraints.txt`, grounding thresholds and prompt identity
frozen unless separately reviewed. No new framework is introduced; "modern"
here means completing the already-designed generation/pgvector path and
evidence-gating every model choice, not adopting new products.

**Offline (knowledge) plane** — mostly exists; gaps marked:
Source Registry (per-source edition, explicit class list, differentiated
rights: store/index/display — **new, owner-filled**) → Acquisition (SHA-256,
exists) → Extraction + Bijoy conversion + QC quarantine (exists; chapter
coverage gate **to add** once real TOCs exist) → Structure-aware chunking
(exists) → **Generation builder** (one immutable snapshot = corpus digest +
BM25 artifact + embeddings + embedder identity; partially exists) →
Validation (corpus-bound golden-v4 + retrieval eval — **to build**; today
sample-bound) → Atomic activation via generation pointer with CAS
(exists) → previous generation retained, old one **retired** (transition
**to implement**) for rollback.

**Online (serving) plane:** API workers load the active generation's
immutable artifacts; BM25 lane from persisted artifact and dense lane from
PostgreSQL/pgvector (`rag_vector_chunks`, existing schema) behind the same
`HybridIndex` interface, fused by RRF, reranked lexically until a measured
ablation justifies the cross-encoder, passed through the unchanged grounding
gate, generated by the existing provider router, then claim-level
verification: `shadow` → calibrated on human labels → `enforce` with real
blocking and a surfaced status (`verified` / `partially_supported` /
`unverified` / `refused`). Per-stage latency/TTFT instrumentation exists;
remaining work is dashboards/alerts and SSE load evidence.

**Evaluation plane:** golden-v4 authored by Bangla educators, stratified by
class/subject, bound by corpus digest + embedder identity + prompt hash (the
v3 identity mechanism already records these — the corpus it binds to must
become the served one). No baseline is ever regenerated to make a change pass.

## 6. Phasing

- **Phase 0 (this slice, executed now):** generated API contract inventory +
  drift test; README counts corrected from generation; source-registry
  checker surfacing missing/placeholder rights text, unknown editions,
  derived class attribution and language mislabels from committed manifests
  (differentiated per-use rights remain an owner record — the B2 core);
  this design + plan. Zero serving-behaviour change.
- **Phase 1 (owner gates, manual):** approved Class 6 textbook + rights
  record; educator label commission; DPIA draft selection + signature;
  production Postgres/pgvector host provisioning. Each has exactly one
  named next action (§4).
- **Phase 2 (serving integration):** pgvector dense lane behind existing
  interfaces in shadow-compare, persistent BM25 artifact, `retired`
  transition, real `enforce` blocking — each behind its boot guard and
  approved separately per project `AGENTS.md` §14.
- **Phase 3 (evaluation binding):** golden-v4 on served corpus, CI artifact
  provisioning so `retrieval-eval` cannot silently skip, embedder benchmark
  per the pre-registered protocol (`benchmark-protocol.md`), cross-encoder
  ablation.
- **Phase 4 (scale/ops evidence):** SSE concurrency load tests, rollback
  rehearsal on the live topology, physical Android + offline matrix,
  `markdownlint` findings fixed then wired (B13).

## 7. Non-goals and anti-goals

Non-goals: rewriting the backend or frontend; changing grounding thresholds,
`top_k`, prompt text, retention windows, consent version, or helpline numbers;
committing NCTB corpus content; regenerating `baseline_v3.json`; lowering any
coverage/lint ratchet. Anti-goal: a system that answers more but proves less —
every phase must keep refusal a correct, measurable outcome.

## 7a. Rollout note (added 2026-12-12 after whole-branch review)

The Phase 0 plan's "no `src/` changes" constraint applied to Phase 0 only.
Phase 1 (executed under owner delegation the same day) changed serving-plane
code in disclosed, test-pinned ways — OCR extraction lane (default-off),
retained-generation rollback, Class 6 subject mapping, acquisition
validation — and regenerated the committed corpus provenance
(`corpus_manifest.json`: 9 → 15 sources, 847 → 1,731 source chunks,
2,486 served index chunks).

Deploy rules that follow:

1. **Deploy code and corpus artifacts atomically.** The new manifest's
   hashes/fingerprint describe the 15-source corpus; serving the new code
   against a stale 9-source `data/nctb/` (or vice versa) mismatches derived
   digests and must be treated as a failed deploy, per
   `apps/api/scripts/check_corpus_manifest.py`.
2. **Pre-deploy legal gate (I2):** the six Class 6 textbooks carry
   `display_excerpts: "not_confirmed"` in
   `data/nctb/manifests/source_registry.json`. Do not deploy the new corpus
   to student-facing serving until legal confirms excerpt display.
   Report-mode checker exit 0 is not clearance.
3. Served answers change for Class 6 topics once deployed (real textbook
   chunks, OCR-extracted; digit fidelity is a known OCR limitation pending
   educator audit). Two legacy covers also changed class-attribution basis
   (level-range → detected) via OCR-recovered covers; loader targets are
   unchanged.
4. Legacy extracts shifted slightly with the already-pinned pypdf 7.2.0
   (e.g. usable pages 91 → 93 incl. OCR'd covers) — this is the correct
   current-pin extraction, recorded here because it was a side effect.
5. OCR builds now preflight (`--ocr` refuses without pdftoppm/tesseract-ben)
   and count per-page OCR failures into QC summaries.

## 8. Review focus (failure inputs the phases must pin with tests)

1. Corpus absent in CI → eval must report NOT RUN, never silent green.
2. HSC/unknown-edition source enters registry → checker must flag, not pass.
3. Verification `enforce` with an unsupported claim → answer blocked (Phase 2 test).
4. API route added without regenerating inventory → drift test fails.
5. Banglish/typo query on class without textbook → grounded=false refusal surface intact.
