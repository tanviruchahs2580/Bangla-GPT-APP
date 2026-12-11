# Backend Audit Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the Tier-1 enterprise blockers found by the 2026-12-11 backend audit without breaking existing features, and backlog Tier-2/3 with owners.

**Architecture:** Audit-first (central gates + 5 parallel read-only specialist audits, load-bearing claims re-verified in code), then TDD fixes that are fail-closed and preserve default-configuration behaviour. No stack rewrite; modernization is targeted (see report §4).

**Tech Stack:** Python 3.12 local / ≥3.11 target, FastAPI (locked 0.162.2), SQLAlchemy 2 sync (locked 2.1.8), Alembic, pytest, ruff, mypy.

**Spec:** `docs/superpowers/specs/2026-12-11-backend-enterprise-audit-design.md`

## Global Constraints

- Grounding gate frozen: coverage ≥0.5, <2 absent terms, `top_k=3` (AGENTS.md §7); never regenerate `eval/baseline_v3.json` in a retrieval/prompt PR.
- `constraints.txt` hash-pinned — never hand-edit; no new dependency without pip-compile regeneration.
- `retrieval/` must not import `services/` (import-linter `retrieval-does-not-reach-up`); inject redactors.
- No async SQLAlchemy conversion; sync sessions only.
- Children's data: PII redaction before any egress (LLM, embedding, reranker); audit `detail` never carries PII/content.

## Review Focus

- Inline-mode boot must schedule retention but arq mode must not double-run (ledger-claimed, once/day).
- Production SQLite boot must refuse silent `create_all`; image must migrate before serving; non-prod tests must still bootstrap.
- Remote embedding must never receive raw student text, even if a future caller forgets wiring — production wiring injects the redactor.
- Rate limiter must keep fail-open/fail-closed semantics exactly under the Lua rewrite.

---

### Task 1: Inline retention loop (OPS-02/DB-02)

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/initialize/schedulers.py`
- Modify: `apps/api/src/bangla_gpt_api/initialize/lifespan.py`, `initialize/__init__.py`
- Test: `apps/api/tests/test_backend_audit_remediation.py`

**Interfaces:**
- Consumes: `jobs.run_retention_job(session_factory, settings) -> dict` (`jobs.py:310`, ledger-claimed).
- Produces: `initialize.schedulers._run_retention_loop(...)`; `app.state.retention_task`; `retention_owner` in `scheduler_topology` log.

- [x] **Step 1: Write failing tests** — inline boot exposes `retention_task`, arq boot does not.
- [x] **Step 2: Run to verify RED** — `pytest tests/test_backend_audit_remediation.py`) → attribute absent.
- [x] **Step 3: Implement loop + lifespan wiring + shutdown cancel.**
- [x] **Step 4: Run targeted tests** — GREEN.
- [x] **Step 5: Commit** — pending (no commit requested this session).

### Task 2: Alembic authority in production (DB-01)

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/initialize/dependencies.py` (`_safe_init_db`)
- Modify: `Dockerfile` (CMD)
- Test: `apps/api/tests/test_backend_audit_remediation.py`

**Interfaces:**
- Consumes: `Settings.is_production`, `database_url`; Alembic env reads `get_settings().database_url` (`alembic/env.py:87`).
- Produces: populated persistent prod DBs never receive `create_all`; empty ones get head schema + `alembic_version` stamp (`_prod_persistent_bootstrap`); image runs `alembic upgrade head` before gunicorn.

- [x] **Step 1: Write failing tests** — empty prod SQLite bootstraps at head with stamp; populated prod DB untouched; non-prod still creates; Dockerfile CMD orders alembic before gunicorn.
- [x] **Step 2: Run to verify RED.**
- [x] **Step 3: Implement skip + CMD.**
- [x] **Step 4: Verify** — tests GREEN; fresh disposable SQLite `alembic upgrade head` → head `c7d9e1f3a5b7`.
- [x] **Step 5: Commit** — pending.

### Task 3: Remote embedder egress discipline (SEC-02/F-05)

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/retrieval/embedding.py` (`RemoteEmbedder(redact=...)`, `build_embedder(..., redact=...)`, https factory check reusing `retrieval.reranker._endpoint_is_private_network`)
- Modify: `apps/api/src/bangla_gpt_api/initialize/dependencies.py` (inject `redact_pii` wrapper)
- Test: `apps/api/tests/test_backend_audit_remediation.py`, `tests/test_remote_embedder.py` (fixtures → https)

- [x] **Step 1: Write failing tests** — MockTransport capture shows phone redacted; public http refused; RFC-1918 literal allowed.
- [x] **Step 2: Run to verify RED.**
- [x] **Step 3: Implement injection + factory check.**
- [x] **Step 4: Run targeted tests** — GREEN (`test_remote_embedder`, `test_rag_v5`).
- [x] **Step 5: Commit** — pending.

### Task 4: Asymmetric query embedding (F-06)

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/retrieval/vector.py` (`VectorIndex.search`)
- Test: `apps/api/tests/test_backend_audit_remediation.py`

- [x] **Step 1: Write failing test** — fake embedder with `embed_query` records `query` lane.
- [x] **Step 2: Run to verify RED** (`['passage'] != ['query']`).
- [x] **Step 3: Implement preference via `getattr`.**
- [x] **Step 4: Run tests** — GREEN.
- [x] **Step 5: Commit** — pending.

### Task 5: Atomic rate-limit TTL (OPS-13)

**Files:**
- Modify: `apps/api/src/bangla_gpt_api/ratelimit.py` (Lua `_INCR_WITH_TTL_LUA`)
- Test: `apps/api/tests/test_backend_audit_remediation.py`, `tests/test_ratelimit_backends.py` (fakes → `eval`)

- [x] **Step 1: Write failing test** — recording fake asserts one `eval` per check + TTL set.
- [x] **Step 2: Run to verify RED.**
- [x] **Step 3: Implement Lua; update fakes.**
- [x] **Step 4: Run tests + mypy** — GREEN.
- [x] **Step 5: Commit** — pending.

### Task 6: Backup pruning completeness (OPS-12)

**Files:**
- Modify: `scripts/backup_loop.py` (`prune_old`)
- Test: `apps/api/tests/test_backend_audit_remediation.py`

- [x] **Step 1: Write failing test** — expired `.sql.gz` pruned, fresh kept.
- [x] **Step 2: Run to verify RED.**
- [x] **Step 3: Implement dual glob.**
- [x] **Step 4: Run tests** — GREEN.
- [x] **Step 5: Commit** — pending.

### Task 7: Full verification

- [x] **Step 1:** `cd apps/api && python -m pytest -q --cov=bangla_gpt_api --cov-branch --cov-report=json` then `python scripts/check_coverage_floors.py coverage.json` — 2315 passed, 15 skipped, 89.51% global, floors 35/35 (2026-12-11)
- [x] **Step 2:** `ruff check . && ruff format --check . && mypy src` — all clean
- [x] **Step 3:** `python -m bangla_gpt_api.evaluation.cli --gate`; `check_eval_binding.py`; corpus manifest legs; lockfile/changelog checks — all exit 0
- [x] **Step 4:** Write `docs/audit-2026-12-11-backend/AUDIT-REPORT.md`; self-review diff

## Self-review

Spec coverage: Tier-1 fixes = Tasks 1–6; Tier-2/3 = report backlog (behaviour/governance changes excluded by design, with reasons). Step scan: each task carries its own RED/GREEN cycle. Type consistency: `run_retention_job`, `_run_retention_loop`, `retention_task`, `build_embedder(redact=)`, `RemoteEmbedder(redact=)` names used consistently. Review Focus items each exercised by the Task 1/2/3/5 tests above.
