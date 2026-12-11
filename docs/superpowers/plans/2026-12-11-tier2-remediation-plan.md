# Tier-2 Remediation Plan (2026-12-11 follow-up)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Disposition every Tier-2/3 item from `docs/audit-2026-12-11-backend/AUDIT-REPORT.md` §6: fix under TDD where fail-closed/testable; defer with rationale where the fix needs an owner/legal decision, a live cutover, or would alter frozen grounding semantics.

**Architecture:** Batches — (1) session/boot hardening (SEC-01/03/04-part/07/09/10-warn, F-09), (2) privacy-path fixes (SEC-06 IP, SEC-08 sweep, SEC-12/F-08 redaction, F-07 Bijoy tutor conversion, F-10 screening), (3) DB migration + data fixes (DB-04/07/08/09/10-part/11, SEC-04 durable revocation, SEC-05 audit validation), (4) API/ops code (BE-04/06/07, OPS-06/07/11, F-02 binding+baseline), (5) infra/docs (SEC-11 compose caps, OPS-03 alerts, OPS-05/10 docs, GOV-01 DPIA draft, count/docstring corrections).

**Tech Stack:** As Tier-1 (`docs/superpowers/plans/2026-12-11-backend-audit-remediation-plan.md`).

**Spec:** `docs/audit-2026-12-11-backend/AUDIT-REPORT.md` §6 (backlog source).

## Global Constraints

- No behaviour break for default/test configuration; production-only refusals follow the existing `_validate_*` house pattern and are called out as operator actions in the final report.
- Grounding gate frozen (coverage ≥0.5, <2 absent, top_k=3); F-03/F-04 semantics changes are measured/reported, not silently landed.
- Baseline regen (F-02) lands as its own clearly-separated file change; Tier-1/2 retrieval changes were verified not to move sample-eval numbers (identical 0.8080 pre/post).
- New migration must pass: fresh-chain upgrade, upgrade-from-head-39, downgrade, `alembic check`, migration invariant tests. Never edit an applied migration.
- `constraints.txt` untouched (no new deps).

## Review Focus

- Renewed/spawned tokens (login, renew, impersonation, MFA) all carry a trustworthy `auth_time`; legacy tokens fail export freshness but keep working until expiry.
- Production boot refusals (SEC-01/07) must not break test-env boots; fixtures updated only where they simulate production.
- Revocation DB fallback must fail closed exactly like the cache path and never resurrect on cache outage.
- Hardening migration must abort cleanly (not corrupt) on databases violating the new CHECKs.

---

### Batch 1 — Session & boot hardening
- [x] SEC-09: `auth_time` claim (preserved on renew), 24h absolute cap in `get_current_user`
- [x] SEC-03: export requires `auth_time` ≤10 min (403 `fresh_auth_required`)
- [x] SEC-01: prod boot refuses `LLM_DATA_USE_TIER=unset` with billable provider
- [x] SEC-07: prod boot refuses `PASSWORD_MIN_LENGTH<15`
- [x] SEC-10: prod boot warns (non-breaking) on `registration_email_conflict=disclose`
- [x] F-09: prod boot requires declared embedder identity when corpus dir configured

### Batch 2 — Privacy paths
- [x] SEC-06 (part): `consent_ip` via trusted-proxy derivation (last XFF) when `trust_proxy_headers`
- [x] SEC-08: boot sweep re-encrypts legacy plaintext `phone_enc` (mirror TOTP sweep)
- [x] SEC-12 + F-08: `redact_pii` on teacher-generator inputs and tutor extra-instruction/context fields
- [x] F-07: Bijoy-detected tutor questions converted before screening+retrieval
- [x] F-10: screen `search_query` and history turns (fail-closed)

### Batch 3 — DB (one new migration + code)
- [x] DB-04/09/11 + SEC-05(part): CHECKs (class_level, mastery bounds, rag state/singleton, audit_log.action allowlist), FKs (rag_active_generation→generations, rag_vector_chunks→generations PG), `expires_at` indexes, `(user_id, created_at)` on ai_jobs
- [x] SEC-04: durable `revoked_tokens` table; logout/imp-revoke write DB+cache; `get_current_user` checks DB
- [x] DB-07: retention ages `quiz_attempts` (730d w/ answer_log) + used student/school invites (grace)
- [x] DB-08: export adds `school_id`, ai_jobs payload/result, chat grounding fields, student-visible assignments
- [x] DB-10 (part): AiJob claim CAS `WHERE status='queued'`; `claim_period` reclaim CAS; DB-15 PG `SET TIME ZONE UTC`; DB-16 pool 5/+10

### Batch 4 — API/ops code
- [x] BE-04: dedupe default-school helper onto `services/upsert.get_or_create`
- [x] BE-06: typed schemas for 4 `dict` response ops (verify payloads first)
- [x] BE-07: `asyncio.to_thread` remaining inline DB calls in async tutor handlers
- [x] OPS-06: `/ready` deep-checks cache ping; uptime workflow probes `/ready`
- [x] OPS-07: worker startup production guards (subset) + compose env forwarding
- [x] OPS-11: log envelope `ts`/`level`/`service`
- [x] F-02: binding check fails on missing identity; baseline regenerated (separate change)
- [x] SEC-05 (part): `write_audit` validates action allowlist + detail key allowlist
- [x] F-04: citation shadow-mode measurement run (report only)

### Batch 5 — Infra & docs
- [x] SEC-11: compose `cap_drop: [ALL]` + `no-new-privileges` (api/worker); SEC-04: redis persistence + `noeviction`
- [x] OPS-03: `BackupStale` alert; backup_loop surfaces offsite failure as non-zero heartbeat metric/log
- [x] OPS-08: pin CI service images if digests obtainable; else documented
- [x] OPS-05/10: runbook §7.1 facts refresh + rehearsal record; SLO proposal → approval-ready
- [x] GOV-01: DPIA draft (unsigned, clearly marked)
- [x] DB-13/14: AGENTS.md counts (44/39/265/prompt-v2/847/1598), stale docstrings fixed

### Deferred with rationale (report §8)
F-03 (grounding semantics + golden negatives needed), F-04 enforce flip (needs calibrated evidence + approval), SEC-06 full guardian-verified consent (product/legal), SEC-07 MFA-required (login-flow feature), SEC-10 generic default (breaks web auto-login; needs frontend), SEC-11 Redis AUTH + read-only rootfs (secret provisioning), DB-03/OPS-01 live cutover (deployment operation, rehearsal doc provided), OPS-04 corpus artifact provisioning (external storage), OPS-09 environment reviewers (needs reviewer identities), BE-02/03/05/08 (refactor churn > value now), DB-10 Elo locking (live only on PG), feedback retention window (policy), BE-09 floor raises (QA-owned; tests may be added).

### Verification (per batch + final)
Targeted test files per item (RED first) → `ruff/mypy` → affected suites → final full `pytest --cov` + floors + eval gate + corpus + alembic fresh/upgrade/downgrade legs.
