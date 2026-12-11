# Bangla GPT Backend — Enterprise QA & Audit Report

Date: 2026-12-11 · Scope: complete backend (`apps/api`, 141 source files) ·
Standard: enterprise software-agency SWE SOP (evidence-first audit → tiered
fix → independent verification) · Spec: `docs/superpowers/specs/2026-12-11-backend-enterprise-audit-design.md` ·
Plan: `docs/superpowers/plans/2026-12-11-backend-audit-remediation-plan.md`

## 1. Executive verdict

**VERIFIED-EFFECTIVE, with enterprise sign-off blockers that are mostly
deployment/governance, not application code.** The backend is well above
pilot grade: hash-pinned/digest-pinned supply chain, fail-closed production
boot guards, Argon2id + hashed single-use tokens, systematic GDPR
export/erasure, a boot-guarded grounding gate that refuses rather than
fabricates, and an unusually strict test/coverage/eval ratchet system
(2,315 tests). Five Critical/High defects were fixed in this session under
TDD (Section 5). The remaining blockers to enterprise sale/deployment with
children's data are: **no DPIA**, live topology bypassing the shipped
compose/monitoring stack (OPS-01), same-host-only backups (OPS-03), export
without step-up auth (SEC-03), revocable-token store fragility (SEC-04),
self-attested guardian consent (SEC-06), and the real-corpus eval having no
hosted runner (OPS-04/F-01). All are backloged with owners in Section 6;
none requires a rewrite.

Two audit agents failed with a provider `tool_choice` error on first dispatch
and were relaunched successfully; every load-bearing claim below was
re-verified by the lead auditor in code or by executed gates (subagent claims
were treated as input, not fact).

## 2. Gate evidence (executed centrally, this session)

| Gate | Command | Result |
|---|---|---|
| Full tests (baseline, pre-fix) | `cd apps/api && python -m pytest -q` | 2303 passed, 15 skipped |
| Full tests + coverage (post-fix) | `python -m pytest -q --cov=bangla_gpt_api --cov-branch --cov-report=json` | **2315 passed, 15 skipped, coverage 89.51%** (exit 0) |
| Coverage floors | `python scripts/check_coverage_floors.py coverage.json` | 35/35 modules ≥ floor |
| Ruff / format / mypy | `ruff check .`, `ruff format --check .`, `mypy src` | clean (141 files) |
| Eval gate | `python -m bangla_gpt_api.evaluation.cli --gate` | PASS — hit@3 404/406=0.9951, redteam 36/36 PASS, grounded 0.8080 |
| Golden-24 | `python scripts/evaluate_golden.py` | accuracy 0.9167, exit 0 |
| Eval binding | `python scripts/check_eval_binding.py` | exit 0 **with notice**: baseline has no identity (F-02) |
| Corpus manifest | `check_corpus_manifest.py --data-dir data/nctb --corpus-dir data/nctb` | OK (847 source / 1598 index chunks) |
| Lockfile / changelog | `check_lockfile.py`, `check_changelog.py` | exit 0 (34 deps; 785 commits) |
| Import-linter | `lint-imports` | **NOT VERIFIED locally** — tool not declared/installed (BE-01); CI enforces (`import-linter==2.15` ad-hoc) |
| Alembic fresh upgrade | `alembic upgrade head` on disposable SQLite | exit 0, head `c7d9e1f3a5b7` |
| Live host probe (ops audit) | unauthenticated GETs | `/health` 200, `/ready` 200, `/metrics` **403** (correct) |

TDD RED→GREEN was observed for every Tier-1 fix (4–6 failing tests first,
then passing). One mid-flight regression (11 production-boot tests) was
caught by the full suite and fixed by refining the DB-01 design before
sign-off; no failure was left unreported in the test output.

## 3. Verified current condition (strengths, with evidence)

- **AuthN/Z:** Argon2id OWASP params, decoy-burn anti-enumeration, atomic
  lockout, HS256+jti+iss/aud JWT, token-epoch revocation, hash-only
  single-use tokens claimed atomically (`auth/security.py`, `auth/single_use.py`,
  `routers/deps.py:307-325` role aliases; zero hand-rolled auth found).
- **Privacy:** Fernet `encrypt_pii_strict` refuses without key; boot refuses
  plaintext/weak keys; tutor path redacts+meters PII before egress
  (`services/pii.py`, `services/tutor.py:308-328`); systematic export/erasure
  (34 tables, metadata-derived completeness test); append-only-by-convention
  audit with ids/outcome-only detail at all sampled call sites.
- **RAG honesty:** Bangla-block tokenizer, NFKC+ZWSP normalizer with offset
  map, bounded Banglish/Bijoy lanes; grounding gate boot-guarded against
  weakening (`main.py:535-567`); vector-only needs shared Bangla bigrams;
  refusal is a correct outcome (`INSUFFICIENT_EVIDENCE_ANSWER`, grounded=false).
- **DB:** single linear Alembic chain (39 migrations, 39/39 downgrades),
  44 tables, 52 FKs all explicit-ondelete/index-covered/test-pinned,
  chunked idempotent retention deletes, savepoint `get_or_create`.
- **Ops/CI:** hash-verified deps, digest-pinned images, non-root,
  SHA-pinned actions, blocking pw-audit/semgrep/Trivy/gitleaks/CodeQL,
  Postgres CI leg, branch protection on 9 checks, provider timeout budgeting
  inside the 60s worker timeout, `/metrics` token-gated in production.

## 4. Modern-stack assessment ("latest tech" — targeted, not churn)

Already current (locked): FastAPI 0.162.2, SQLAlchemy 2.1.8, Pydantic 2.14,
Python 3.11 target/3.12 local, PEP-604 unions, lifespan, `select()` style,
tz-aware datetimes, uvicorn/gunicorn, arq+Redis. A framework rewrite would
break the sync-DB topology and the SQLite-live deployment for zero measured
benefit — **rejected** (see spec Approaches).

Adopt incrementally, each behind its existing gate:
1. **Python 3.13 CI leg** (additive evidence; code targets 3.11) — BE-10.
2. **Declare `import-linter` in dev extras** + regenerate lock via
   pip-compile (never hand-edit `constraints.txt`) + pre-commit hook — BE-01.
3. **Real embedder lane** (remote already implemented; neural E5 exists):
   only after F-05 redaction (done), F-06 prefix fix (done), Class-6 labels,
   corpus rebuild, re-measurement, then baseline regen in a **separate**
   reviewed PR — F-01/F-02. Bangla-bigram guard stays.
4. **Cross-encoder reranker / neighbour expansion**: implemented, off by
   default; enable behind sample+real eval A/B.
5. **pgvector ANN** behind the existing `VectorIndex` contract with
   brute-force parity checks.
6. **OpenTelemetry tracing** + structured-log envelope (`ts/level/service`),
   traceparent into arq jobs — OPS-11.
7. **Postgres as live topology** (drill documented) with PgBouncer/pool
   budget — DB-03/DB-16.

## 5. Tier-1 fixes executed this session (all VERIFIED post-fix)

| ID | Fix | Files |
|---|---|---|
| OPS-02/DB-02 | Inline lifespan now owns a daily retention loop (was arq-only; live inline mode never purged children's data). `job_runs` ledger still bounds to 1/day | `initialize/schedulers.py`, `lifespan.py`, `__init__.py` |
| DB-01 | Production persistent DBs never get bare `create_all`: populated DBs untouched, empty DBs bootstrapped at head **with `alembic_version` stamp**; image CMD runs `alembic upgrade head` before gunicorn | `initialize/dependencies.py`, `Dockerfile` |
| SEC-02/F-05 | Remote embedder: injected PII redactor (production wiring always injects `redact_pii`) + factory refuses cleartext HTTP to public hosts (reranker parity) | `retrieval/embedding.py`, `initialize/dependencies.py` |
| F-06 | `VectorIndex.search` prefers `embed_query` (neural E5 asymmetric lane was dead code) | `retrieval/vector.py` |
| OPS-13 | Redis rate-limit INCR+EXPIRE → single atomic Lua script | `ratelimit.py` (+ test fakes) |
| OPS-12 | Backup pruning covers `app-*.sql.gz` (Postgres dumps were never pruned) | `scripts/backup_loop.py` |

New pin file: `apps/api/tests/test_backend_audit_remediation.py` (12 tests).
Neighbour fixtures updated where the new policy requires it
(`https://embed.test` in `test_remote_embedder.py`; `eval` fakes in
`test_ratelimit_backends.py`). **No behaviour change for default
configuration** (local embedder, non-prod bootstrap, memory limiter).

## 6. Tier-2 backlog (prioritized; owner + verification per item)

### Enterprise blockers (close before enterprise sale/deployment w/ children's data)

| ID | Issue | Fix | Owner | Verification |
|---|---|---|---|---|
| GOV-01 | No DPIA (AGENTS §15) | Produce DPIA covering chat content, academic records, guardian contacts, LLM/embedding subprocessors | Principal Architect / DPO | DPIA doc reviewed; SEC-01/06 decisions recorded in it |
| OPS-01 | Live = hand-run SQLite container; compose monitoring/worker/redis/release deploy dormant (`DEPLOY_ENABLED` unset) | Adopt compose as live topology OR codify hand-run in IaC (`deploy/`) + wire Prometheus/Sentry | DevOps/SRE | `docker ps` shows monitoring stack; alert drill fires |
| OPS-03 | Backups same-host only, stale (newest 2026-12-09 at audit), no stale alert, offsite unset | Offsite sync + `BackupStale` alert + failure metric | DevOps/SRE | Broken-source drill alerts ≤2× interval; offsite restore passes |
| OPS-04/F-01 | Real-corpus retrieval gate runs nowhere on hosted CI (sample=78 chunks gates PRs) | Restricted corpus artifact + `require_corpus=true` scheduled leg | AI Engineer | Dispatched run executes real eval; perturbed baseline fails |
| F-02 | `baseline_v3.json` has no identity; binding check passes on absence | Regenerate via `--write-baseline` in **separate reviewed PR**, then fail on missing identity | AI Engineer only | `check_eval_binding.py` OK without notice; `--gate` PASS |
| SEC-03 | Bulk export needs bearer only (full child record incl. chat + consent_ip) | Password re-auth / fresh-auth window for `/users/me/export` (mirror erasure) | Backend Engineer | Token-only export → 401/403; fresh password → 200 |
| SEC-04 | Revocation keys in evictable/no-persistence Redis (allkeys-lru 64MB) → revoked tokens can resurrect; prod allows memory backend w/ warning | Persistent `noeviction` security store; refuse memory/allkeys-lru in prod | Backend + DevOps | Revoke → FLUSHALL/restart → still rejected |
| SEC-06 | Guardian consent self-attested; student self-reconfirms; `consent_ip` = proxy peer | Guardian/school-verified consent flow recording method+actor; trusted-proxy IP derivation | Backend + Product | Actor-matrix tests; behind-proxy IP = last XFF |
| SEC-01 | `LLM_DATA_USE_TIER=unset` boots production (deliberate, F-042) | Owner records vendor terms, sets tier; then refuse `unset` in prod | Owner (operator) | Boot matrix: unset/free-unacked raise |
| SEC-05 | Audit append-only by convention only (no DB trigger/privileges, no action/detail validation) | DB privileges/trigger + `write_audit` allowlists; erasure via security-definer path | Backend + DBA | UPDATE/DELETE as app role fails; erasure still works |

### High-value hardening (schedule next)

SEC-07 password floor/MFA-required for staff roles + breached-corpus check ·
SEC-08 legacy plaintext `phone_enc` sweep (mirror TOTP sweep) · SEC-09
absolute session cap + revoke-on-renew · F-03 false-refusal 20.2% (query-side
glossary/title resolution, thresholds untouched) · F-04 citation-verification
shadow→enforce measurement · F-08 redact `extra_instruction`/context fields ·
OPS-02 follow-up: retention freshness alarm on `job_runs` · DB-07 age
`quiz_attempts` + used invites, window `feedback` · DB-08 export
field-level completeness (`school_id`, ai_jobs payload, chat grounding fields,
subject-visible assignments) · BE-01 declare import-linter in lock ·
OPS-05 rehearse live rollback + refresh runbook §7.1 facts.

### Medium/Low (planned, non-blocking)

BE-02 providers↔services cycle extraction · BE-03 god-module splits (slices
only) · BE-04 dedupe default-school helper onto `services/upsert.py` ·
BE-05 `StudentUser` alias · BE-06 typed schemas for 4 `dict` ops + coded 422 ·
BE-07 `to_thread` remaining inline DB calls · DB-04 CHECK-constraint
hardening migration (23 tables) · DB-05 CONCURRENTLY/NOT VALID migration
discipline · DB-06 migration-hash CI guard · DB-09 RAG-generation FK/CHECK +
activation CAS · DB-10 Elo/AiJob CAS (before PG adoption) · DB-11 `expires_at`
indexes · DB-15 TZ-UTC contract · F-07 Bijoy query-path conversion ·
F-09 prod-boot embedder-identity requirement · F-10 screen `search_query`/
history · SEC-10 registration enumeration default→`generic` · SEC-11
container hardening (`cap_drop`, read-only rootfs, Redis AUTH) · SEC-12
teacher-generator PII redaction · OPS-06 deep `/ready` + uptime probing
`/ready` · OPS-07 worker heartbeat + prod guards · OPS-08 pin CI service
images/pip · OPS-09 production-environment approval gate (before enabling
deploy) · OPS-10 approved SLOs · OPS-11 OTel/logging envelope.

### Doc/count drift (one docs-only PR, separate from code)

AGENTS.md: 42→**44 tables**, 36→**39 migrations**, 252→**265 test files**,
`PROMPT_VERSION tutor-prompt-v1`→**v2** (code+test agree at v2,
`services/tutor.py:252`), chunks 852→**847/1598**; runbook §7.1 live
image/predecessor names; `services/retention.py:6` nonexistent
`jobs.run_retention_sweep` name; FK-enforcement docstrings (DB-13).

## 7. Residual risks & not-verified items

- **NOT VERIFIED:** `lint-imports` locally (BE-01 — CI runs it); Postgres CI
  leg (evidenced in config, not executed here); live-host state beyond the
  ops agent's probe (no deploy/restart/migration performed — by design);
  web/Android (out of scope); penetration test (audit was code+config+gate
  evidence, not exploitation).
- **Deliberate residuals:** regex safety screening is an arms race (redteam
  36/36 today); `redact_pii` covers phone/email/NID only (names/DOB/images
  out of scope — state in DPIA); single Fernet root key, no rotation window;
  eval faithfulness is deterministic-overlap on mock (`UNVERIFIED-LIVE`),
  never present mock numbers as live-model quality.
- **201-row scope note:** `docs/remediation/` (untracked, 2026-11-19, stale
  base) was pre-existing and left untouched; `*.db` working-tree files remain
  treated as PII artifacts per AGENTS §15.

## 8. Change inventory (this session)

Modified: `Dockerfile`, `initialize/{__init__,dependencies,lifespan,schedulers}.py`,
`ratelimit.py`, `retrieval/{embedding,vector}.py`, `scripts/backup_loop.py`,
`tests/{test_ratelimit_backends,test_remote_embedder}.py`.
Created: `tests/test_backend_audit_remediation.py`,
`docs/superpowers/specs/2026-12-11-backend-enterprise-audit-design.md`,
`docs/superpowers/plans/2026-12-11-backend-audit-remediation-plan.md`, this report.
Not done (by design): no commit/push (not requested), no CHANGELOG edit
(Principal-Architect-owned artifact), no baseline/constraints/retention/
consent/helpline changes (separately-owned acts), no production deployment.

---

# Addendum 2026-12-11 (Tier-2 execution, same day)

Executed under `docs/superpowers/plans/2026-12-11-tier2-remediation-plan.md`
(TDD per item; 39 new pins in `tests/test_tier2_remediation.py`).

**Post-change evidence (VERIFIED):** full suite **2,353 passed, 15 skipped**
(coverage 89.53%, floors **35/35** after targeted branch tests);
ruff/mypy/format clean; eval gate PASS (bound baseline, rendered numbers
unchanged: grounded 0.8080, hit@3 0.9951, redteam 36/36); binding OK
without notice; corpus OK; lockfile/changelog OK; **Postgres leg executed
locally** on a disposable pgvector container: fresh `alembic upgrade head`
→ check clean → downgrade one step → re-upgrade, plus PG-mode tier2 subset
5/5 (container removed after). `lint-imports` remains **NOT VERIFIED**
locally (tool still undeclared — BE-01 deferred, see below).

## Dispositions

**Fixed:** SEC-01 (unset tier refused) · SEC-03 (fresh-auth export) ·
SEC-04 (durable `revoked_tokens` + DB check; compose redis
appendonly/noeviction) · SEC-05 part (action CHECK + allowlist + detail-key
validation; DB trigger/privileges deferred) · SEC-06 part (consent_ip
trusted-proxy derivation) · SEC-07 (prod password floor 15) · SEC-08
(phone sweep + strict-default flip) · SEC-09 (`auth_time` + 24h cap;
revoke-on-renew deferred — in-flight race rationale in code) · SEC-10 part
(boot warning; generic default deferred — breaks web auto-login) ·
SEC-11 part (cap_drop/no-new-privileges; Redis AUTH deferred) ·
SEC-12/F-08 (redaction: teacher inputs, extra_instruction, context block) ·
F-02 (binding strict + baseline regenerated bound — **commit this file
alone FIRST at merge time**, before the Tier-1/2 retrieval-adjacent changes;
sample-eval numbers verified identical pre/post) · F-04 measured (shadow
run = no delta on mock; enforce flip deferred for owner decision) ·
F-06/F-07/F-09/F-10 (Bijoy boundary conversion via shared repaired helper;
embedder-identity boot guard; search_query screening) · DB-04/09/11
(hardening migration `f0a1b2c3d4e5`: CHECKs, rag FKs incl. PG vector FK,
expires_at + ai_jobs indexes) · DB-07 (retention: quiz_attempts, used
invites, revoked_tokens) · DB-08 (export: school_id, chat grounding
fields, ai_jobs payload/result/error/attempts, student-received
assignments/short-tests) · DB-10 part (AiJob claim CAS, claim-period
reclaim CAS, generation activation CAS; Elo locking deferred — live only
on PG) · DB-13 (docstring corrections) · DB-14 (AGENTS counts: 45 tables /
40 migrations / 267 tests / prompt-v2 / 847+1598 chunks) · DB-15 (PG
session TZ=UTC) · DB-16 (pool 5/+10) · BE-04 (single savepoint
default-school helper) · BE-06 (typed MFA/purge/system-info schemas) ·
BE-07 (finalize+commit off the event loop) · OPS-03 (heartbeat gauges +
marker + BackupStale/BackupOffsiteFailing alerts; offsite provisioning
open) · OPS-05 part (runbook facts + rehearsal instruction; rehearsal
itself is a host operation) · OPS-06 (`/ready` cache ping + uptime probes
`/ready`) · OPS-07 part (worker production-guard boot via env-gated main
import; heartbeat deferred) · OPS-08 (CI images digest-pinned, pip pinned
26.3.1) · OPS-10 (SLO doc, unsigned) · OPS-11 (log envelope ts/level/
service) · GOV-01 draft (DPIA unsigned).

**Deferred with rationale (not silently dropped):** GOV-01 signature +
SEC-06 full guardian-verified consent + SEC-01 acknowledgement recording +
SEC-05 DB triggers (owner/legal/DBA decisions) · OPS-01/DB-03 live
cutover to compose/Postgres (deployment operation; runbook §7.1a/7.1b +
SLO/DPIA prepared, next deploy must set `LLM_DATA_USE_TIER`,
`PASSWORD_MIN_LENGTH=15`, and Redis) · OPS-04 corpus artifact provisioning
(external storage; runbook §7.1a) · OPS-09 environment reviewers (needs
reviewer identities; exact commands in runbook §7.1b) · SEC-07
MFA-required (login-flow feature) · SEC-10 generic default (needs web
client) · SEC-11 Redis AUTH/read-only rootfs (secret provisioning) ·
F-03 false-refusal (needs golden negatives + grounding-semantics owner
approval; thresholds untouched) · F-04 enforce flip (needs live-model
calibration evidence) · BE-01 import-linter declaration (lockfile regen is
its own reviewed change) · BE-02/03/05/08 (refactor churn > value now) ·
BE-09 floor raises (QA-owned; branch tests added do not lower anything) ·
DB-07 feedback window (policy) · DB-12 teacher_id rename (expand/contract
migration of its own).
