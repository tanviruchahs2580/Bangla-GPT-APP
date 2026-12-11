# Backend Enterprise Audit & Remediation — Design

Date: 2026-12-11 · Scope: `apps/api` backend only (web/Android out of scope) ·
Status: APPROVED by blanket instruction ("full permission … no need to ask";
brainstorming opt-out exercised, audit-first approach chosen)

## Intent and why

An enterprise-grade software agency standard applied to the current backend:
evidence-first QA/audit, identify issues/enterprise blockers/gaps, fix safely
without breaking existing features, and produce a modernization path that uses
current technology where it is measurably safe — not churn for its own sake.
This is a **children's product** (AGENTS.md preamble): children's educational
records and guardian contacts are in scope, so privacy/safety controls outrank
novelty.

## Goals / non-goals / anti-goals

Goals: (1) verified current-state audit with reproduced gate evidence;
(2) fix High/Critical defects that are safely fixable in-session (Tier-1),
fail-closed and default-behaviour-preserving; (3) a prioritized, owned
remediation backlog for everything else (Tier-2/3) with exact verification
commands; (4) a modern-stack roadmap grounded in the actual locked versions.

Non-goals: web/Android audit; live-host operations (deploy/restart/migrate the
production container); regenerating `eval/baseline_v3.json`; changing
retention windows, consent version, helpline numbers, or `constraints.txt`
(all separately-owned/reviewed acts per AGENTS.md §11/§14).

Anti-goals (failure even if "working"): lowering the grounding gate, widening
`top_k`, or fabricating fallbacks to turn refusals into answers; a big-bang
stack rewrite (async SQLAlchemy, framework swap) that breaks sync-DB +
83 router commits; any silent behaviour change for the default (local
embedder, inline jobs) configuration.

## Constraints (project law, AGENTS.md)

- FastAPI ≥0.115 sync SQLAlchemy 2, Alembic, hash-pinned `constraints.txt`
  (never hand-edit); Python ≥3.11 (CI 3.11+3.12), local 3.12.10.
- Grounding gate frozen: coverage ≥0.5, <2 absent terms, `top_k=3`;
  eval gate blocks >2pp regression vs `baseline_v3.json`; baseline regen is
  AI-Engineer-only in its own reviewed change.
- Argon2id, Fernet `encrypt_pii_strict`, hash-only single-use tokens,
  append-only audit, PII never egresses unredacted (AGENTS §6).
- Import-linter 5 contracts; `retrieval/` must not import `services/`
  (redactors are injected, never imported, in that layer).

## Approaches considered

1. **Audit-first, tiered remediation (CHOSEN).** Run every gate centrally;
   parallel read-only specialist audits (security, DB, RAG/eval, ops/CI, API);
   verify load-bearing claims in code myself; fix Tier-1 (Critical/High,
   fail-closed, default-preserving) under TDD; backlog the rest with owners
   and verification commands. Trade-off: Tier-2 items (export step-up,
   consent verifiability, baseline regen, live-topology consolidation) are
   planned, not landed — they are behaviour/governance changes needing their
   own reviewed PRs.
2. **Big-bang modernization** (async SQLAlchemy, new embedder, baseline
   regen in one pass). REJECTED: breaks the sync topology the live SQLite
   deployment depends on, masks retrieval regressions behind a regenerated
   baseline (explicitly forbidden, AGENTS §7/§11), and cannot be verified
   "no mistakes" in one session.
3. **Report-only audit.** REJECTED: user asked to execute fixes; several
   Critical/High defects (retention never scheduled in inline mode,
   `create_all` defeating Alembic on prod SQLite, raw-query embedding
   egress) are small, safe, and fail-closed to fix now.

## Design (what Tier-1 changes, and why each is safe)

| Fix | Change | Why default behaviour is preserved |
|---|---|---|
| OPS-02/DB-02 | Inline lifespan starts a retention loop (`initialize/schedulers.py`, `lifespan.py`); `job_runs.claim_period` bounds it to 1/day across inline+arq | Arq mode unchanged (loop silenced); inline previously ran nothing |
| DB-01 | `_safe_init_db` skips `create_all` for persistent production DBs (PG or SQLite file); image CMD runs `alembic upgrade head` once before gunicorn | Non-prod/:memory: unchanged (all tests); prod gains explicit migration step |
| SEC-02/F-05 | `RemoteEmbedder` accepts injected `redact`; factory refuses cleartext HTTP to public hosts; production wiring injects `services.pii.redact_pii` | Default local lane untouched; only the opt-in remote lane changes |
| F-06 | `VectorIndex.search` prefers `embed_query` when offered | Hashing/remote embedders have no `embed_query` → identical path |
| OPS-13 | Redis INCR+EXPIRE becomes one Lua script | Same counts/TTL semantics, atomically |
| OPS-12 | `backup_loop.prune_old` also prunes `app-*.sql.gz` | Additive glob; SQLite path unchanged |

## What's left to the builder (Tier-2, see AUDIT-REPORT backlog)

Export step-up auth, durable revocation storage, audit-log DB enforcement,
verifiable guardian consent, `LLM_DATA_USE_TIER=unset` boot refusal (owner
records terms first — tracked F-042), session absolute cap, password/MFA
policy, real-corpus eval provisioning, baseline regen (separate PR),
live-topology consolidation (compose/monitoring/worker), Postgres migration,
CHECK-constraint hardening migration, import-linter declaration in lockfile,
DPIA. Each carries an owner and a verification command in the report.
