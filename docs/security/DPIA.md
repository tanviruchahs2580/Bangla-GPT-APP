# Data Protection Impact Assessment — Bangla GPT

> **SUPERSEDED (2026-12-12).** The canonical DPIA is
> `docs/privacy/DPIA_BANGLA_GPT_DRAFT.md` v1.0 (READY_FOR_SIGNATURE,
> unsigned). This draft is retained for history; its §9 open decisions and
> 2026-12-11 control facts are carried into canonical §14/§21. Do not sign
> this copy.

**Status: DRAFT v1 (2026-12-11) — UNSIGNED.** Prepared by the backend
enterprise audit (Tier-2 remediation). This draft does not constitute legal
approval. Open owner decisions are listed in §9; the assessment must be
reviewed and signed by the data controller/DPO before enterprise
deployment with children's data. Companion documents:
`docs/data_minimization.md`, `docs/dpa_template.md`,
`docs/security/threat-model.md`, `docs/ai/risk-register.md`,
`docs/ai/system-card.md`, `docs/backup_dr.md`.

## 1. Processing description

Bangla GPT is an NCTB-textbook-grounded AI tutor for Bangladeshi students
(classes 1–12). Processing operations:

- Account registration (student/teacher/parent/school roles), password
  authentication (Argon2id), optional TOTP MFA.
- Tutoring conversations: free-text questions (Bangla, romanised Banglish,
  legacy Bijoy), optional images, generated answers with textbook citations.
- Learning records: quiz attempts, answer logs, mastery/Elo state,
  revision queues, teacher-generated documents and question papers.
- Guardian contact: parent phone numbers (Fernet-encrypted at rest),
  guardian consent records (version/at/ip), invites.
- Operational data: security audit log (ids/outcome metadata only),
  LLM usage ledger (token counts/cost), rate-limit and revocation state.

## 2. Data categories and classification

| Category | Examples | Classification |
|---|---|---|
| Identity/account | email, password hash, role, school tenancy | Confidential |
| Children's academic records | chat content, answer_log, quiz_json, mastery | **Regulated (child data)** |
| Guardian contact | parent phone (encrypted), consent_ip | Confidential / PII |
| Single-use tokens | stored as SHA-256 hashes only; codes hashed | Credential-equivalent |
| Images | student-uploaded homework photos (vision lane) | Regulated (may contain faces/PII) |
| Operational | audit details (ids/counts), usage tokens | Internal |

## 3. Lawful basis and consent

Guardian consent is versioned (`CONSENT_VERSION = "2026-09-v2"`), stamped
with version, timestamp and IP at registration/reconfirmation, and gates
generation/writes for students. **Known weakness (SEC-06, open):** consent
is currently self-attested — registration accepts a client-supplied boolean
and the student's own account can reconfirm. IP derivation now honours
trusted-proxy headers (2026-12-11), but verifiable guardian/school-mediated
consent remains an open product/legal decision (§9.1).

## 4. Necessity and proportionality

- Data minimisation: `redact_pii` strips phone/email/NID patterns from
  student text before any model egress (metered); audit `detail` carries
  ids/outcomes only; export excludes credential hashes and staff triage
  fields.
- Retention windows are documented design decisions (answer_log 730d,
  ai_usage 365d, ai_jobs 30d, chat/analytics 180d, token grace 30d) and are
  now swept in BOTH deployment modes (inline loop added 2026-12-11; was
  arq-only while the live mode never purged). Feedback comments have no
  window yet (§9.3).
- Grounding discipline: the tutor refuses (`INSUFFICIENT_EVIDENCE_ANSWER`,
  grounded=false) rather than fabricating textbook content; refusal is a
  correct outcome by design.

## 5. Subprocessors and transfers

- **LLM provider** (Gemini/OpenAI-compatible lanes): receives redacted
  question/history/evidence. **Open decision (§9.2):** the contracted
  tier/terms must be recorded (`LLM_DATA_USE_TIER`); production boot now
  refuses `unset` with a billable provider (SEC-01 fix, 2026-12-11), but
  the acknowledgement itself is an operator/legal act.
- **Embedding/reranker lanes** (opt-in, non-default): query egress now
  PII-redacted with HTTPS enforcement (SEC-02 fix, 2026-12-11). Default
  lane is a local deterministic embedder — no egress.
- **SMTP** (verification/digests), **Sentry** (scrubbed error events when
  DSN configured; unset in the audited live topology), hosting/Vercel and
  the Android channel. No other third-party model receives student data.

## 6. Security measures (evidence-linked)

Argon2id (OWASP params); Fernet field encryption refusing plaintext
storage without a key (legacy plaintext guardian phones swept at boot,
SEC-08); hash-only single-use tokens claimed atomically; fail-closed
production boot guards (JWT/CORS/PII/metrics/grounding/LLM-data-use/
password floor); durable + cache token revocation (SEC-04);
fresh-auth-gated bulk export (SEC-03) and password-gated erasure;
append-only-by-convention audit with action/key allowlists (SEC-05 —
DB-level enforcement still open, §9.4); tenancy walls with 404-not-403
anti-oracle answers; digest-pinned images, hash-pinned dependencies;
1232+ automated tests including export-completeness, helpline-policy and
red-team gates.

## 7. Risks to children's rights and freedoms

| Risk | Severity driver | Mitigation status |
|---|---|---|
| Breach of academic/chat records | Single-file SQLite live topology; same-host backups | Backups same-host today (OPS-03: offsite + stale alerts added 2026-12-11, provisioning open) |
| Unlawful model training on children's text | Free-tier provider terms | Boot refuses unrecorded basis (SEC-01); acknowledgement open |
| Consent not evidencing a guardian | Self-attested flow (SEC-06) | IP derivation fixed; flow redesign open |
| Unsafe content reaching a child | Deterministic regex screening arms race | Layered: input screen, output screen, grounded refusal, helplines pinned; red-team gate 36/36 |
| Over-retention | Unused-table growth | Sweep extended 2026-12-11 (quiz_attempts, used invites, revoked tokens) |

## 8. Data subject rights implementation

Access/portability: self-service export (fresh-auth gated, complete
per-user sections incl. conversations, consent evidence, tenancy).
Erasure: password-gated cascade erasure with append-only audit
anonymisation. Rectification: profile/preference edits in-product.
Retention: §4 windows, swept daily in both modes.

## 9. Open decisions (owners required)

1. **Verifiable guardian consent flow** (SEC-06): guardian-linked or
   school-attested consent replacing self-attestation. *Owner: product +
   legal.*
2. **LLM subprocessor terms recorded** (SEC-01): tier + acknowledgement
   date in `docs/playstore/data-safety.md` open item 1. *Owner: operator.*
3. **Feedback retention window**: comments currently retained without a
   window. *Owner: product.*
4. **Audit-log DB enforcement** (SEC-05 remainder): triggers/privileges
   so append-only is database-enforced, not convention. *Owner: DBA.*
5. **Live topology** (OPS-01/DB-03): compose/Postgres consolidation with
   offsite backups; until then the DPIA's infrastructure assumptions carry
   the residuals in §7. *Owner: DevOps/SRE.*
6. **Human safeguarding escalation**: self-harm copy gives helplines
   (১৬২৬৩ / ৯৯৯) but no backend route escalates a disclosure to a
   responsible human. *Owner: safeguarding lead.*

## 10. Review cadence

Re-assess on: new subprocessor or model lane activation, consent-flow
change, live-topology migration, or any personal-data breach. Next review
due on closure of §9 items 1–2 or 6 months, whichever is sooner.

**Sign-off:** Data controller ____________  Date ________  DPO ____________  Date ________
