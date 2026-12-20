# Changelog

All notable changes to this project are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

> **How this file is produced.** Entries are generated from the git commits
> each tag actually contains, grouped by conventional-commit type. They are
> a record of what changed, not a claim about user impact - when that
> matters it belongs in the release notes on the GitHub Release, which the
> release workflow generates from these same commits.

## Unreleased

### Added

- feat(api): SSE concurrent-streaming load probe and evidence
- feat(api): WP-70 personal-data inventory generator
- feat(api): add generated OpenAPI contract inventory and source-registry checker
- feat(api): subject-scoped label candidates and registry-mode blocker counts
- feat(corpus): rebuild NCTB corpus on NFC pipeline (WP-22 core, G-07)
- feat(nctb): add OCR adapter and register approved Class 6 (2025) textbooks
- feat(retrieval): pgvector dense lane behind RAG_VECTOR_BACKEND, default-off
- feat(web): react 19 upgrade (WP-60 step 1)
- feat(web): typescript 6 toolchain (WP-60 step 3)
- feat(web): vite 8 and capacitor 8 toolchain upgrade (WP-04/WP-05)

### Fixed

- fix(api): document RAG_VECTOR_BACKEND in .env.example
- fix(api): phase-0 remediation hotfixes per master plan WP-01/WP-03
- fix(ci): gradle 8.13 wrapper for AGP 8.13, format checker
- fix(ci): guardrails stdlib checker, OCR test fakes, android gradle alignment, e2e poll
- fix(ci): openapi fixture for 409, split extract_pdf page loop
- fix(ci): regenerate native-review sheet, cover corpus missing-file path
- fix(nctb): LF-stable acquisition ledger appends
- fix(nctb): OCR build preflight, failure counting, edition block, label hardening
- fix(nctb): map Class 6 textbook subjects and exempt cited consonants from reph invariant
- fix(retrieval): make retained generations re-activatable for rollback
- fix(web): pin nested katex via overrides, audit clean (WP-63)

### CI/CD

- ci(web): informational TS 7 native type-check step (WP-60)

### Documentation

- docs: canonicalize DPIA as v1.0 ready-for-signature
- docs: fix ledger script path for doc-paths check
- docs: fix repo-relative path in educator labelling protocol
- docs: fix repo-relative path in rollout note
- docs: ledger WP-22 corpus rebuild evidence
- docs: ledger WP-60 blockers and typescript 6 evidence
- docs: ledger continuation decisions (WP-60/63/15/50/70/80)
- docs: regenerate changelog (ledger path fix)
- docs: regenerate changelog after labelling protocol fix
- docs: regenerate changelog after main merge
- docs: regenerate changelog at branch tip
- docs: regenerate changelog at continuation tip
- docs: regenerate changelog for CI fix pass
- docs: regenerate changelog for TS7 CI step
- docs: regenerate changelog for continuation commits
- docs: regenerate changelog for coverage fix
- docs: regenerate changelog for fixture/complexity fix
- docs: regenerate changelog for gradle wrapper fix
- docs: regenerate changelog for pgvector lane slice
- docs: regenerate changelog for phase-0 remediation commits
- docs: regenerate changelog for review fix pass
- docs: regenerate changelog for the enterprise remediation branch
- docs: regenerate changelog for typescript 6 commit
- docs: remediation ledger, owner gates and phase-0 plan
- docs: rollout note and corpus counts for Class 6 ingestion

### Maintenance

- chore(repo): untrack UI evidence screenshots (WP-15)

### Other

- Merge pull request #182 from tanviruchahs2580/dependabot/docker/python-3.13-slim
- data(nctb): ingest approved Class 6 (2025) textbooks via OCR pipeline
- data(nctb): regenerate manifest/eval/candidates under reviewed code
- merge: origin/main (python 3.13-slim docker bump) into remediation branch

## v0.16.0 - 2026-12-12

### Added

- feat(web): khata redesign — tutor composer on the first screen, grounded-answer margin, chalkboard dark theme
- feat(web): show the native build stamp in the footer

### Fixed

- fix(api): enterprise audit remediation - session hardening, schema hardening, durable revocation
- fix(api): register PG timezone listener tolerantly and pin DB-16 pool
- fix(api): tolerance and pins after upstream rebase - PG listener, pool, version parity
- fix(ci): boot-time alembic path, error-code parity, visual baselines and review sheet
- fix(deps): clear two CI drifts that block every PR
- fix(test): PG erasure fixture drops raw vector table; export branch coverage
- fix(web): keep AdminDashboard within its page-size ceiling after purge typing
- fix(web): stop native shells registering the PWA service worker
- fix(web): type the purge response and refresh the OpenAPI fixture version

### Changed

- refactor(api): extract revocation/cap and student-received export helpers

### Documentation

- docs: regenerate the native review sheet (AITutorPage line moved)

### Maintenance

- chore(eval): regenerate baseline_v3 with identity binding
- chore(release): v0.16.0 - CI pins, compose hardening, audit docs and DPIA/SLO
- chore: regenerate the CHANGELOG
- chore: regenerate the CHANGELOG for the khata redesign
- chore: regenerate the CHANGELOG for v0.15.0

### Other

- Merge pull request #138 from tanviruchahs2580/dependabot/pip/apps/api/gunicorn-27.0.1
- Merge pull request #148 from tanviruchahs2580/chore/changelog-0.15.0
- Merge pull request #173 from tanviruchahs2580/claude/intelligent-mayer-f9gnd5
- Merge pull request #174 from tanviruchahs2580/dependabot/pip/apps/api/python-dependencies-287756c870
- Merge pull request #175 from tanviruchahs2580/fix/native-sw-guard-build-stamp
- Merge pull request #176 from tanviruchahs2580/dependabot/npm_and_yarn/apps/web/multi-4b6a187b28
- Merge pull request #177 from tanviruchahs2580/dependabot/npm_and_yarn/apps/web/cross-spawn-7.1.2
- Merge pull request #179 from tanviruchahs2580/dependabot/npm_and_yarn/apps/web/multi-00f335682b


## v0.15.0 - 2026-11-18

### Added

- feat(api): worker metrics, statement_timeout, Sentry rate setting
- feat(web): E1 interaction integrity — ConfirmDialog, toast tones, tokenized shadows
- feat(web): E2 unified loading and empty states
- feat(web): E3 table elevation, mobile card fallback, staff page headers
- feat(web): E4 type-scale rebalance — lift the small steps
- feat(web): E5 phase 2 — self-hosted WOFF2, critical preload, measured fallback
- feat(web): E6 — Android hardware back-button guard for resumable state
- feat(web): E6-lite — PWA app shortcuts for Tutor and Quiz
- feat(web): ResponsiveTable — shared accessible data-table surface, 17 tables migrated
- feat(web): native system UI + brand launcher assets (status bar, splash, adaptive icons)
- feat(web): vc206 back-button priority — keyboard, overlay, in-app history before exit

### Fixed

- fix(android): read the web version from the correct package.json path
- fix(ci): add CodeQL workflow_dispatch for bot-merged release gating
- fix(ci): retry Trivy only on the vulnerability-DB bootstrap failure
- fix(docs): repo-root-relative paths in the new records; sync lockfile root version to 0.15.0
- fix(web): CI fixes — glossary variant, e2e impersonation flow, visual baselines
- fix(web): exempt font faces from the SW runtime-cache FIFO
- fix(web): inset the Android WebView below the system bars (edge-to-edge)
- fix(web): load the real Noto Sans Bengali 600 face
- fix(web): mobile correctness wave — keyboard, notch, update banner, tap targets
- fix(web): tolerate prettier's meta wrapping in the mobile guard test

### Documentation

- docs(architecture): Cloudflare Workers feasibility — retain current platform, gateway PoC-only
- docs(audit): add the 2026-11-18 backend audit register and plan
- docs(privacy): DPIA draft for the children's education platform (Act 63 of 2026)
- docs(readme): name codeql.yml's workflow_dispatch trigger in the CI table

### Tests

- test(api): use varargs in the worker-metric stubs for the vulture gate

### Maintenance

- chore(android): restore LF endings and the trailing newline in build.gradle
- chore(docs): refresh generated native review sheet
- chore(release): regenerate the OpenAPI fixture for 0.15.0; notice the generated maskable icons
- chore(security): record the measured gitleaks waiver for the F-107 fixture
- chore(web): re-baseline the four remaining visual snapshots (Windows leg)
- chore: final execution report, CHANGELOG entries, knip exception for the native splash plugin
- chore: regenerate the CHANGELOG
- chore: regenerate the native-review sheet
- chore: release 0.15.0

### Style

- style: prettier formatting for the M1 stylesheet and meta edits

### Other

- Merge main: absorb the stray prettier commit (superseded by the wave work)
- Merge pull request #137 from tanviruchahs2580/dependabot/pip/apps/api/pypdf-7.0.1
- Merge pull request #141 from tanviruchahs2580/feat/typography-600-weight
- Merge pull request #142 from tanviruchahs2580/feat/typography-600-weight
- Merge pull request #143 from tanviruchahs2580/feat/native-back-button
- Merge pull request #145 from tanviruchahs2580/feat/mobile-platform-hardening
- Merge pull request #147 from tanviruchahs2580/fix/release-gates-0.15.0


## v0.14.0 - 2026-11-17

### Added

- feat(api): bound the prompt copy of conversation history
- feat(api): report eval error split with Wilson 95% intervals

### Documentation

- docs(rag-v5): record the v0.13.0 release and live-sync receipts
- docs(upgrade): record milestone-1 plans and the pgvector readiness decision

### Maintenance

- chore(api): drop the stale type-ignore that failed mypy src
- chore(web): mirror the 0.14.0 version into package-lock.json
- chore(web): regenerate the OpenAPI fixture at 0.14.0
- chore(web): regenerate the OpenAPI fixture for 0.14.0
- chore: regenerate the CHANGELOG
- chore: regenerate the native-review sheet
- chore: release 0.14.0

### Other

- Merge pull request #126 from tanviruchahs2580/dependabot/github_actions/actions/attest-build-provenance-4.2.2
- Merge pull request #127 from tanviruchahs2580/dependabot/github_actions/github/codeql-action/upload-sarif-4.39.3
- Merge pull request #128 from tanviruchahs2580/dependabot/github_actions/docker/build-push-action-7.4.0
- Merge pull request #129 from tanviruchahs2580/dependabot/github_actions/actions/setup-node-7.1.0
- Merge pull request #130 from tanviruchahs2580/dependabot/github_actions/docker/login-action-4.8.0
- Merge pull request #139 from tanviruchahs2580/feat/eval-error-split-wilson
- Revert "chore(api): drop the stale type-ignore that failed mypy src"


## v0.13.0 - 2026-11-15

### Added

- feat(rag-v5): serving-parity index build CLI + dense-lane comparison harness
- feat(tutor): pin the exact non-answer sentence (tutor-prompt-v2)

### Fixed

- fix(rag-v5): make the pgvector gate real (384-dim tests + CI step)
- fix(tests): load the build CLI by path (bare pytest has no cwd on sys.path)
- fix(tests): register the loaded CLI module in sys.modules before exec
- fix(tutor): capacity-model-compatible v2 wording (230 tokens)

### CI/CD

- ci: re-fire the main pipeline after the #125 merge

### Documentation

- docs(rag-v5): record the v0.12.0 release and live-sync receipts
- docs(rag-v5): wave plan, full system design, and the RAG reference base

### Maintenance

- chore: regenerate the CHANGELOG
- chore: release 0.13.0

### Other

- Merge pull request #125 from tanviruchahs2580/feat/rag-v55-tutor-efficiency


## v0.12.0 - 2026-11-15

### Added

- feat(rag-v5): generation registry, atomic activation, pgvector store (W3/W4)
- feat(rag-v5): neural embedder adapter, verification modes, boot guards (W2/W7)

### Fixed

- fix(rag-v5): CI round-1 fixes — typed field, autogenerate exclusion, factory coverage, sheet
- fix(rag-v5): seams helper attribute, env example entries for the new settings

### Changed

- refactor(tutor): extract _verification_status (complexity ratchet)

### CI/CD

- ci: re-fire the main pipeline after the #124 merge
- ci: re-fire the main pipeline for the v0.12.0 tag gate

### Maintenance

- chore(release): bump version to 0.12.0 (RAG V5 foundation wave)
- chore(semgrep): reviewed allowlist entry for the RAG V5 pgvector store
- chore: regenerate the CHANGELOG
- chore: regenerate the native-review sheet

### Other

- Merge pull request #124 from tanviruchahs2580/feat/rag-v5-semantic-pgvector
- Merge pull request #99 from tanviruchahs2580/dependabot/github_actions/actions-f6b5f3bf45
- merge: main (dependabot action pin + refire) into RAG V5


## v0.11.2 - 2026-11-14

### Fixed

- fix(data): mastery reconciliation heals up, never shrinks (BGPT-DATA-001)
- fix(db): widen users.totp_secret for the ciphertext form
- fix(security): encrypt TOTP seeds at rest (BGPT-SEC-001)
- fix(web): map the new mfa_unavailable code in the error table (F-111)

### CI/CD

- ci: re-fire the main pipeline after the #123 merge

### Tests

- test(migrations): advance the chain head pin to a5b7c9d1e3f7

### Maintenance

- chore(release): bump version to 0.11.2 (audit V2 P1 hardening wave)
- chore: regenerate the CHANGELOG
- chore: regenerate the native-review sheet (i18n additions)

### Style

- style: format the migration invariants test

### Other

- Merge pull request #123 from tanviruchahs2580/fix/audit-v2-p1-hardening
- ops(audit-v2): explicit gate statuses, scheduler topology, deployment contract, risk acceptances


## v0.11.1 - 2026-11-14

### Fixed

- fix(api): serve the /api route alias so the Capacitor APK can log in

### CI/CD

- ci: re-fire the main pipeline after the #122 merge

### Maintenance

- chore: regenerate the CHANGELOG

### Other

- Merge pull request #122 from tanviruchahs2580/fix/apk-api-prefix-alias


## v0.11.0 - 2026-11-14

### Added

- feat(eval): record and enforce the identity a benchmark measured
- feat(nctb): resource caps on the untrusted-PDF parse path (V4 G7)
- feat(retrieval): book and year metadata filters through both lanes
- feat(retrieval): candidate-pool dedup by content hash and source identity
- feat(retrieval): neighbor expansion of the selected evidence (gated, default off)
- feat(retrieval): the cross-encoder rerank stage (pluggable, degrades safely)
- feat(retrieval): the v2 benchmark sweep — pool depths measured, not assumed

### Fixed

- fix(api): SSE error frames carry refused_reason, matching the JSON refusal envelope (V4 S8)
- fix(api): answer 401 for bad_current_password everywhere
- fix(api): bound the teacher support-plan listing
- fix(api): clear the fresh vulture findings
- fix(api): declare every 403 code the routers actually raise
- fix(api): keep sync DB hops off the event loop
- fix(api): loud non-Bangla exclusion, subject redaction in logs, rebuild idempotence (V4 S3-S6)
- fix(auth): revocation stamps must be naive UTC like the other writers
- fix(boot): validate the openai lane, unknown providers and the direct parent-link
- fix(config): treat blank forwarded env values as unset
- fix(corpus): rebuild manifest after pipeline edits; exempt ask rows from stagger
- fix(deps): default-deny outside the staff tenant, scope the force-change exemption, home the consent gate
- fix(eval): restore the coverage floor the identity writer dropped
- fix(eval): the 24-question gate grades the served tutor wiring
- fix(eval): the gate refuses to pass on a missing baseline
- fix(eval): wire the neighbor-expansion stage into the eval CLI's tutor stack (V4 Phase 3)
- fix(jobs): reclaim period slots orphaned by a kill
- fix(ops): forward the documented operator knobs through compose
- fix(pii): redact BD landline numbers before egress
- fix(privacy): retention sweeps the unused expired invites
- fix(rag): private-network reranker exception requires an IP literal, not a hostname prefix (V4 review P1)
- fix(rag): refuse cleartext reranker egress endpoints (V4 S7)
- fix(retrieval): reindex unpack and sweep lint; regenerate the CHANGELOG
- fix(retrieval): verify the remote embedder dimension once it is known
- fix(security): enforce the password policy on join-school
- fix(tutor): fold the query boundary through the shared normalizer
- fix(tutor): honest metering and diagnostics for locally-produced refusals
- fix(tutor): stream route honours the all-or-nothing turn contract
- fix(web): X-02 canonical return-path policy preserves the deep link on every /login bounce
- fix(web): close the contrast-guard blind spot and repair two AA failures
- fix(web): present live-region answer content without a fade
- fix(worker): thread the job bodies, retry same-period, wire observability

### Changed

- refactor(api): extract _log_load_exclusions to restore the complexity ratchet
- refactor(retrieval): inject the rerank stage's egress seams (import-linter layering)
- refactor(retrieval): one metadata predicate for every lane (complexity ratchet)

### CI/CD

- ci(automerge): arm GitHub auto-merge on every PR aimed at main
- ci(automerge): contents write is required for the auto-merge mutation
- ci(automerge): grant contents write alongside pull-requests write
- ci(automerge): re-arm on synchronize so amended PRs never unhook
- ci(automerge): the header must be YAML comments, not a docstring
- ci: re-fire the main pipeline (the #118 merge push dispatched nothing)
- ci: re-fire the main pipeline after the #119 merge
- ci: re-fire the main pipeline after the #121 merge
- ci: re-trigger the main pipeline after the #116 merge

### Documentation

- docs(ci): document the automerge workflow
- docs(ci): name the automerge dispatch trigger
- docs(env): document the rerank-stage knobs
- docs(native-review): regenerate the UI-strings sheet for three new keys
- docs(rag): RAG V2/V3 phase-0 baselines, audit and elevation plan
- docs(rag): fix two path defects the doc-paths guardrail caught
- docs(rag): retrieval engine v2 design (stage-by-stage, defaults-preserving)
- docs(rag-v4): 13-step user-journey e2e evidence — 213 passed / 0 failed locally on 8010/5273 (V4 Phase 7)
- docs(rag-v4): end-to-end traces of 3 representative questions with evidence ids (V4 Phase 4)
- docs(rag-v4): fix loader path in source-registry pipeline map (doc-path gate)
- docs(rag-v4): governance artifacts — architecture review, implementation plan, baseline manifest, evidence ledger, ADR drafts, SLO proposal, execution log (V4 Phases 6/8/9)
- docs(rag-v4): measured neighbor-expansion experiment — structural no-op on the sample gate corpus (V4 Phase 3)
- docs(rag-v4): phase-0/1 evidence — current state, source registry, R@1 investigation
- docs(rag-v4): record independent review outcome and the P1 egress hardening in the governance artifacts
- docs(safety): record the deliberate over-refusal trade-off
- docs: refresh data-minimization inventory to the current retention sweep (V4 S9)
- docs: regenerate the native-review sheet after the safety comment edit

### Tests

- test(a11y): emulate reduced motion for the axe snapshot
- test(api): add a boot-and-behave smoke for the audited surfaces
- test(api): align two stale pins with the deliberately flipped contracts
- test(api): pin the pytest-asyncio fixture loop scope
- test(e2e): point the question-paper row locator at the renamed button
- test(e2e): poll STU-16 for the settled post-deletion state
- test(e2e): poll X-02 for the settled fail-secure URL
- test(retrieval): degenerate-path coverage for the rerank stage
- test(retrieval): pin the three uncovered embedding arcs (audit F-3 follow-through)
- test(retrieval): the protocol test sends text documents, as the stage contract defines

### Maintenance

- chore(api): trace the dead flush branch, stale comments and doc drift
- chore(docs): regenerate the native-review sheet
- chore(docs): regenerate the native-review sheet (terminal state)
- chore(rag): regenerate the real-corpus retrieval report after the v2 stages
- chore(release): bump version to 0.11.0
- chore(release): mirror 0.11.0 into the web lockfile root
- chore(release): regenerate the OpenAPI fixture at 0.11.0
- chore(release): regenerate the OpenAPI fixture from current metadata
- chore(web): regenerate the OpenAPI contract fixture
- chore: regenerate the CHANGELOG
- chore: regenerate the native-review sheet and the CHANGELOG

### Style

- style(retrieval): the metadata predicate as one boolean expression (pinned-ruff SIM103)
- style(tests): drop the unused RemoteEmbedder imports (pinned-ruff F401)
- style(tests): hoist the indexable_text import out of the test body
- style(worker): ruff format
- style: ruff + prettier formatting fixes from CI lint gates (PR #120)

### Other

- Merge pull request #106 from tanviruchahs2580/dependabot/npm_and_yarn/apps/web/web-dependencies-d295a55970
- Merge pull request #109 from tanviruchahs2580/dependabot/pip/apps/api/python-dependencies-dc56fc3da1
- Merge pull request #110 from tanviruchahs2580/feat/rag-v3-phase-0-baseline
- Merge pull request #111 from tanviruchahs2580/feat/rag-v2-stage-a-evidence-binding
- Merge pull request #112 from tanviruchahs2580/fix/eval-binding-coverage-floor
- Merge pull request #113 from tanviruchahs2580/fix/backend-audit-remediation
- Merge pull request #114 from tanviruchahs2580/ci/automerge-and-e2e-determinism
- Merge pull request #115 from tanviruchahs2580/docs/safety-over-refusal-register
- Merge pull request #116 from tanviruchahs2580/test/stu16-delete-race
- Merge pull request #117 from tanviruchahs2580/fix/baseline-identity-binding
- Merge pull request #118 from tanviruchahs2580/fix/live-region-no-fade
- Merge pull request #119 from tanviruchahs2580/feat/retrieval-engine-v2
- Merge pull request #120 from tanviruchahs2580/feat/bangla-gpt-rag-v4-readiness
- Merge pull request #121 from tanviruchahs2580/chore/release-0.11.0


## v0.10.0 - 2026-11-11

### Added

- feat(api): add a paired-prompt fairness probe harness
- feat(api): add a token-budgeted, duplicate-free evidence assembler
- feat(api): add an AI generation kill switch with a refusal envelope
- feat(api): add page numbers and a running header to PDF exports
- feat(api): answer with cited excerpts when the provider is unavailable
- feat(api): carry the assignment memberships and teacher prefs in the export
- feat(api): enforce answer language integrity and bound the evidence set
- feat(api): expose and stamp the served corpus identity
- feat(api): gate the golden set, retrieval hit@k floor and red team in one command
- feat(api): make the NCTB corpus artifacts reproducible and self-verifying
- feat(api): make the registration email-conflict posture configurable
- feat(api): refuse a free-tier provider boot without a data-use record
- feat(api): refuse to serve a corpus under a different embedder
- feat(api): select the verification mail language instead of one constant
- feat(api): stamp the shared sources on chunk rows and record ablation samples
- feat(api): tag every operation and give core request models examples
- feat(api): trace answers, version prompts, degrade and bound generation
- feat(dx): add the Makefile task runner and the contributor setup path
- feat(eval): add the semantic validation layer for structured outputs
- feat(eval): generate the golden set from curriculum constructs, with intervals
- feat(rag): P1 corpus quality — section metadata, sentence packing, content-addressed ids, shared lexicon, evidence budget
- feat(rag): P2/P3 retrieval performance, live reindex, gate honesty, calibrated confidence and citations
- feat(rag): port surviving audit features onto the v3-hardened upstream baseline
- feat(web): apply the numeral and plural policy at the i18n boundary
- feat(web): bound, scope and version the offline layer
- feat(web): pin the PWA identity, prompt for updates, and show a real 404
- feat(web): wave-2 frontend quality pass
- feat(web,docs): apply the Bangla glossary and register policy

### Fixed

- fix(api): bound the quadratic email scans and fence strips
- fix(api): break timestamp ties in the newest-first lists
- fix(api): carry the answer log, AI prefs and quiz_json in the export
- fix(api): cite and name the password policy, keep it length-only
- fix(api): deduplicate cross-source chunks at index build
- fix(api): delete the dead password rule and the caller-less OCR entry point
- fix(api): drop the single-column indexes the composites already serve
- fix(api): extend the moderation screen and citation verdicts
- fix(api): feed ranks to the family-B MRR helper and assert fractions
- fix(api): fingerprint pipeline modules by content, not by line endings
- fix(api): fold the search subject lane through the shared normalizer
- fix(api): forward the AI kill switch through the compose env map
- fix(api): gate generator payloads on the semantic validator
- fix(api): give every foreign key an explicit ON DELETE policy
- fix(api): ground on evidence mass, screen answers and declare image text as data
- fix(api): jitter provider retries, share the stream tail, report real provider health
- fix(api): keep AI jobs terminal, replay idempotent keys, bound analytics reads, guard grounding
- fix(api): label the served confidence figure as a retrieval heuristic
- fix(api): let the mailer reach a local sink that speaks plain SMTP
- fix(api): log failed logins and armed account lockouts
- fix(api): make AI jobs idempotent, retried and bounded
- fix(api): make tenancy, invite, impersonation and purge answers honest
- fix(api): make the parked deploy contract runnable and green
- fix(api): make the pyproject version reader and Sentry hook type-check
- fix(api): make the suppression reasons valid mypy comments and type the jitter
- fix(api): make the write paths honest about consent, cost and confirmation
- fix(api): mark the SSE stream no-cache and unbuffered
- fix(api): name the production Sentry environment and the Grafana login user
- fix(api): narrow the identity block list to NUL and bidi controls
- fix(api): normalise the search query in every retrieval lane
- fix(api): open the validating job status before the generator call
- fix(api): pin pypdf to the CVE bundle fix 6.21.4
- fix(api): put every error path in the coded envelope
- fix(api): read the NCTB class signal from the cover, never invent one
- fix(api): refuse production boot on the bundled sample corpus
- fix(api): reject NUL and bidi controls in identity fields
- fix(api): require a per-user AI budget in production
- fix(api): resolve roman and glossary terms as alternative surfaces
- fix(api): resolve the mail language at every verification-mail caller
- fix(api): return the guardian invite id and list live invites
- fix(api): sanitize analytics event prop values, not just key names
- fix(api): scrub PII from Sentry events before they are sent
- fix(api): send Retry-After on the limiter's 429
- fix(api): serialise every response timestamp as ISO-8601 UTC Z
- fix(api): share one Bangla normalizer and size chunks in real tokens
- fix(api): ship only government-documented helplines in the self-harm refusal
- fix(api): single-source the version fallback from pyproject
- fix(api): stop the phone rule from masking request ids in logs
- fix(api): stop the second redaction pass from destroying structured log lines
- fix(api): validate and canonicalise the guardian phone, share Bangla name fixtures
- fix(api): write the openapi fixture with platform-independent bytes
- fix(ci): make the native-review sheet platform-independent
- fix(ci): stop splicing contexts into the deploy script and land the SEC-18 triage
- fix(compose): forward the production boot-guard keys from .env
- fix(data): age chat rows by their own timestamps and keep the sweep drainable
- fix(db): re-assert the drifted CHECK, add the hot-path indexes, exact money
- fix(deploy): align the web build context and worker healthchecks
- fix(deploy): mirror the Permissions-Policy into the self-hosted hosts
- fix(docs): stop citing the untracked coverage report as a repo path
- fix(docs,test): point every QA-record link at the new report and make the inline-script guard case-insensitive
- fix(e2e): refuse to seed the shared e2e accounts outside test lanes
- fix(e2e): seed a consented student, not a placeholder version
- fix(e2e): take the consent step the gate now requires
- fix(e2e): wait for the answer, not for a control that is correctly disabled
- fix(eval,api): satisfy the full-tree type check on the new modules
- fix(pwa): offline navigations answer 200 — restore the install prompt
- fix(pwa): the offline-shell spec discovers the cache by prefix; changelog regen
- fix(rag): P0 audit fixes — calibrated confidence, refusal parity, search hygiene
- fix(rag): a spelling repair may widen retrieval but can no longer certify
- fix(rag): name the Assamese codepoints instead of writing them
- fix(rag): out-of-corpus weight floor gated on corpus scale; kg gap test made deterministic
- fix(rag): rebuild the corpus text pipeline and make its gate blocking
- fix(rag): satisfy the CI ratchets on the audit port
- fix(rag): state the pragma reason the slop guard demands (embedding retry tail)
- fix(rag): treat client-owned prompt fields as untrusted and stop refusing repaired Bangla terms
- fix(scripts): make the smoke, backup and rolling-deploy scripts honest
- fix(scripts): stop piping curl output into the interpreter
- fix(security): refuse guardian grants under impersonation and mark support-session audits
- fix(tests): audit-p2 fixtures use the canonical engine_url (Linux CI sqlite path)
- fix(web): add the missing states, a keyboard contract and readable control boundaries
- fix(web): close the two CodeQL alerts on the wave-2 code
- fix(web): delete the account with one navigation
- fix(web): format and sort with the app language, not the device
- fix(web): gate read-aloud on an installed Bengali voice
- fix(web): give every route one outline and one page heading
- fix(web): give the trend its meaning back to assistive tech
- fix(web): import the invite types instead of inline module refs
- fix(web): keep the bell count outside parentheses in its name
- fix(web): keep the session when the server throttles the probe
- fix(web): keep white label text above AA on every accent fill
- fix(web): label the confidence badge a heuristic in both languages
- fix(web): make guardian invite codes revocable from the Me page
- fix(web): make the Bangla typography rules honest to the loaded faces
- fix(web): make the skip-link target focusable and stabilise the e2e sweeps
- fix(web): make the tutor handoffs survive a remount
- fix(web): map the two newer photo-refusal codes to their copy
- fix(web): name an unsupported attachment type instead of claiming it is too large
- fix(web): name every API detail code in the error table
- fix(web): name the accepted image types in the tutor attachment refusal
- fix(web): put the visible label back into the brand's accessible name
- fix(web): read the machine code out of the FastAPI detail envelope
- fix(web): refresh the dependency register and clear the undici alert
- fix(web): regenerate the lockfile root version to 0.9.3
- fix(web): render every failed state honestly and wire the consent gate
- fix(web): render teacher and offline counts through the numeral policy
- fix(web): replace the last text-glyph icons with lucide marks
- fix(web): require a chapter for evidence-backed generators
- fix(web): restore the skip link and a main landmark on every route
- fix(web): restore the time of day in the server formatter
- fix(web): say a query failed instead of rendering it as empty
- fix(web): scope offline copies to their user and bound the storage budget
- fix(web): send the purge confirmation the API requires
- fix(web): serve the offline retry script under the shipped CSP
- fix(web): show localized copy when a chapter quiz fails to start
- fix(web): state Argon2id and the real data flows in the privacy page
- fix(web): state the reason on every suppression and pin the saved state
- fix(web): stop the reduced-motion stub leaking across shuffled tests
- fix(web): stop the streaming placeholders from colliding on React keys
- fix(web): stream SSE unbuffered from nginx and honour the deploy contract
- fix(web): tie a field's error and hint to the control it wraps

### Security

- security: close the child-safety screen evasions and the PII egress leaks

### Performance

- perf(web): cache immutable assets and revalidate the SPA shell on Vercel

### Changed

- refactor(api): drop the caller-less iter_corpus_search helper
- refactor(api): name the mail-quota window constant
- refactor(api): share one activity summary and one chapter-accuracy rollup
- refactor(api): share one evidence-block helper across every generator
- refactor(api): split build_data_export and ask_stream below the ratchet
- refactor(api): split routers/common.py by concern
- refactor(api): split the grade-D functions and enforce a complexity budget
- refactor(api): split the three functions over the complexity budget
- refactor(rag): split the coverage gate into helpers to stay inside its complexity budget
- refactor(web): drop the exports knip proves unreferenced
- refactor(web): name the last loose colours as design tokens
- refactor(web): share the classroom sort helper across the teacher pages
- refactor(web): split QuizPage and AdminDashboard under the line budget
- refactor(web): split the chapter reader out of LearnPage

### Build and dependencies

- build(deps): declare the direct imports, review the update groups, label the image
- build(deps): record the created Dependabot labels
- build(docker): shrink the API build context and probe readiness
- build(web): refresh the lock to the newest in-range dependency versions

### CI/CD

- ci(docs): run the PowerShell quick start on windows-latest and tighten the docker job
- ci(e2e): install all three browsers before the engines pass
- ci(eval): run the golden hit@3 and red-team gates on every PR
- ci(guardrails): gate semgrep, hadolint and the shipped npm tree
- ci(release): refuse tag/version drift and tag images by commit sha
- ci(security): scope the gitleaks allowlist to values, not test paths
- ci: audit the locked set with --skip-editable
- ci: audit the shipped lock, not the runner environment
- ci: gate per-module coverage floors and Lighthouse budgets
- ci: gate the visual matrix on a windows runner; close the last test-infra gaps
- ci: give the Windows quick-start job the documented Node 24
- ci: pin setuptools to the release fix for GHSA-xmj3-9gf7-h52w
- ci: quote a step name that broke the workflow parse
- ci: run the import-linter step once, from the repository root
- ci: run the suites shuffled and pin the workflow tool installs
- ci: run the three-engine Bangla pass and guard the workflow tables

### Documentation

- docs(ai),test(api): close the helpline row in the system card and land the SSE contract test
- docs(ai): add AI risk register
- docs(ai): add incident response procedure
- docs(ai): add system card for the tutor
- docs(api): document the SSE contract and the pagination shape
- docs(api): name fpdf2 as the only PDF engine in qp_pdf
- docs(api): re-measure the two mypy gap counts in pyproject
- docs(api): regenerate the route baseline from the served schema
- docs(archive): give every archived report its own historical banner
- docs(archive): state that the archived ratings are self-assessed
- docs(contributing): record the measured bootstrap and the identity policy
- docs(corpus): name the fingerprinted modules by their real paths
- docs(env): drop the stale VERSION value from the dev template
- docs(i18n): add Bangla terminology glossary proposal
- docs(markdownlint): clear the mechanical backlog and scope MD024 to siblings
- docs(ops): publish the environment-variable matrix
- docs(ops): write down the API versioning policy and the test budgets
- docs(playstore): ground the store copy in the curriculum corpus
- docs(privacy): rebuild the data-minimization doc from the real schema
- docs(qa): publish the 2026-10-29 QA report and archive the predecessor
- docs(qa): publish the 2026-10-30 report and close the wave-2 register
- docs(qa): reconcile the wave-2 report with the register and verification
- docs(qa): record the production deploy and the Android login outage root cause
- docs(qa): refresh the native-review sheet and check in the docs lint config
- docs(qa): tag the F-203 flow evidence in the register copy of the report
- docs(rag): correct the script-share definition and record the latency spread
- docs(rag): map the as-built pipeline and correct the overstated claims
- docs(rag): record the latency range of both verification runs
- docs(rag,ai): document the generation, validation and escalation reality
- docs(repo): add the code of conduct, issue forms and a real security channel
- docs(runbook): document the planned-maintenance window
- docs(runbook): verify the procedures, complete the alert list, add incident basics
- docs(security): add threat model
- docs(security): merge the two scan registers into one
- docs(security): refresh the threat model with the shipped controls
- docs: add the C4 views, truth-fix the checklist and pipeline, complete the index
- docs: derive the version from pyproject and drop the phantom build-arg
- docs: drop the emoji markers from living documents
- docs: index the environment matrix and refresh the size inventory
- docs: index the new AI, security and language documents
- docs: index the unlisted living documents and rebaseline the routes
- docs: mark the historical scores as self-assessed and record asset provenance
- docs: name the real CORS setting and boot-guard file in the checklist
- docs: name the real paths in the glossary and the RAG architecture notes
- docs: never name the derived image tag VERSION
- docs: record the browser storage inventory and the applicable-law flags
- docs: record the retention semantics, the corrected threat model and the audit report
- docs: refresh the native-review sheet and changelog for the hardening wave
- docs: regenerate the changelog for the CI-repair commits
- docs: regenerate the changelog for the CI-repair round 2
- docs: regenerate the changelog for the hardening wave
- docs: regenerate the changelog for the type-import commits
- docs: regenerate the native-review sheet after the badge copy change
- docs: rotate the QA record and point the living docs at it
- docs: route baseline regenerated with POST /admin/reindex; changelog
- docs: state the CI coverage of both quick-start paths precisely
- docs: state the live SQLite busy_timeout in the backup runbook

### Tests

- test(api),docs(qa): make the event-props guard engine-agnostic and correct the report's counts
- test(api),docs: cover the auth race/degraded paths and regenerate the changelog
- test(api): assert a refused admission leaves the generation lane usable
- test(api): assert the messages route's real 200 instead of accepting either code
- test(api): end the remaining fixed wall-clock waits in the suite
- test(api): enforce per-module coverage floors on the critical paths
- test(api): execute SEC-08/SEC-09 injection and client-boundary probes
- test(api): give the seam factory the new corpus_digest attribute
- test(api): guard the contract artefacts and tighten the weak assertions
- test(api): guard the qp_pdf docstring engine claim
- test(api): inject the token clock and budget the suite's long sleeps
- test(api): keep the vulture gate green and make the SSE abort test terminate
- test(api): make deprecation warnings fatal and add property tests
- test(api): remove the TTL-boundary race from the claim test
- test(api): scope the property-test fixture per test, not per module
- test(api): wave-2 suites for authz, mail verification, corpus identity and coverage
- test(e2e): assert the invite expiry copy, not the last muted element
- test(e2e): cover the audit flow matrix gaps
- test(e2e): expect the assignment deadline in the product zone
- test(e2e): let the preview service-worker test register its worker
- test(e2e): lift the harness tutor limiter to the sanctioned 240
- test(e2e): make the X-02 session-clock flow deterministic on any runner
- test(e2e): pin the next-user chip check to the server-side list
- test(e2e): reach the seeded history via search and budget 3G on the bundle
- test(e2e): reconcile the wave-2 specs with the shipped app
- test(e2e): search for the seed's last turn, not a doubled index
- test(e2e): select the 6/W2 room wherever the teacher UI renders a roster
- test(rag): bm25 module at demonstrated 100% branch coverage — dead score-gate branch documented via pragma, term_stats pin, synthetic-corpus arc probes
- test(rag): close the per-module floor gaps the port introduced (embedding endpoint errors, bm25 min_score arcs, paragraph splitter)
- test(rag): embedding endpoint count-mismatch rejection covers the remaining floor line
- test(scripts): catch an error-table key that left the dictionary
- test(web): assert the ZWNJ form against the fold the app performs
- test(web): carry BD-convention names through fixtures and the parent seed
- test(web): commit the Lighthouse budget config for the CI gate
- test(web): execute the wave-2 perf, a11y and console probes
- test(web): follow the retitled copy and the Bangla digit policy in the e2e flows
- test(web): give asynchronous assertions a fair runner budget
- test(web): give the activity heatmap suite a local wait budget
- test(web): hold the client types to the served OpenAPI schema
- test(web): isolate module state so shuffled runs are deterministic
- test(web): lock the offline page to what script-src 'self' allows
- test(web): make the no-synthetic-bold engine assertion able to fail
- test(web): pin the INP CI budget to 1000 ms with the CWV line recorded
- test(web): pin the maintenance route, the bilingual fallback and page size
- test(web): pin the tutor capture and regenerate the reviewed baselines
- test(web): read the teacher greeting from the h1 the page now has
- test(web): record the composer ceiling raise the CodeQL fix required
- test(web): record the justified page-size raises in the ratchet
- test(web): repair the wave-2 C1 flow spec before running it
- test(web): replace the remaining e2e fixed sleeps with signal waits
- test(web): run the contract extractor over the shipped client
- test(web): run the critical journeys at the mobile viewport
- test: write the non-conforming script fixtures as escapes

### Maintenance

- chore(api): add hypothesis and pytest-randomly to the dev extra and lock
- chore(api): regenerate the hash-locked constraints against the current index
- chore(api): remove the dead arguments and gate the tree with vulture
- chore(api): state a reason on every suppression and name the repeated limits
- chore(ci): wire the unwired gates and correct the instruction file
- chore(contract): regenerate the recorded OpenAPI fixture
- chore(corpus): regenerate the tracked artifacts from one build
- chore(dx): close the cheap pre-commit parity gaps
- chore(git): map the historic personal address in a mailmap
- chore(openapi): regenerate the served-schema fixture for POST /admin/reindex and document the operator-only gap in the web contract test
- chore(rag): audit follow-through — refreshed eval baseline, red-team 36, nightly real-corpus workflow
- chore(rag): rebase polish — transport typing, v3 corpus artifacts regenerated
- chore(rag): rebuild the corpus so the manifest fingerprint matches the tree
- chore(release): 0.10.0
- chore(web): add the dead-code and import-cycle gates to the dev toolchain
- chore(web): gate knip in CI and wire it into make
- chore(web): refresh the 360px tutor baselines against the consented seed
- chore(web): refresh the four 360px tutor baselines the wave moved
- chore(web,scripts): drop the three unrendered locale keys and gate new ones
- chore: add the pre-push and commit-msg hooks the note listed
- chore: ignore the Android build output at the repo root
- chore: regenerate the CHANGELOG
- chore: regenerate the CHANGELOG (native-review commit)
- chore: regenerate the CHANGELOG and the native-review sheet
- chore: regenerate the native-review sheet
- chore: regenerate the native-review sheet for the audit string changes
- chore: regenerate the native-review sheet for the new strings
- chore: regenerate the native-review sheet for the refactor's line shifts

### Style

- style(api): format the auth race-path tests
- style(e2e): normalise the endings the hooks require
- style(scripts): restore the blank line after the bn_scan docstring
- style(scripts): state why the boto3 import carries a type ignore
- style(tests,docs): satisfy the end-of-file and line-ending hooks
- style(web): apply prettier to the wave's sources and re-measure two ceilings
- style(web): format the wave-2 files and use a string-built glyph regex
- style(web): prettier the invite type imports
- style(web): wrap the attachment test's file list at the formatter's width
- style: land the hook normalisations from the wave-2 close-out
- style: pre-commit end-of-file normalisation
- style: pre-commit/ruff normalisation on the audit port (line endings, import order, sheet)
- style: ruff-format the loader section comment; changelog

### Other

- Merge pull request #101 from tanviruchahs2580/fix/rag-audit-enterprise
- Merge pull request #104 from tanviruchahs2580/fix/enterprise-audit-v2
- Merge pull request #105 from tanviruchahs2580/fix/audit-remediation-wave3
- Merge pull request #107 from tanviruchahs2580/chore/refresh-visual-baselines
- Merge pull request #108 from tanviruchahs2580/chore/release-0.10.0
- Merge pull request #93 from tanviruchahs2580/fix/pwa-install-offline-200
- Merge pull request #94 from tanviruchahs2580/qa/enterprise-v2-hardening
- ci,style: point lint-imports at the root contract; format the composer; refresh the review sheet


## v0.9.3 - 2026-10-27

### Added

- feat(api): production connection posture, truthful readiness, boot index metric; full-suite Postgres parity in CI (#29)
- feat(db): enforce the value invariants, and make the FK indexes real
- feat(i18n): land Bangla copy for the status and impersonation strings
- feat(mobile): a Play Store launch pack and an Android build gate
- feat(rag): event-loop hardening, hot-path observability, follow-up retrieval; gate CI on retrieval baselines + CodeQL SAST (#27)
- feat(rag): retrieval-quality rework - fair gate, query lanes, measured rank lift
- feat(web): login page background image with dark/light theme sync
- feat(web): student section background image with dark/light sync
- feat(web): wire the revocation surface — server-side logout, password-confirmed erasure, sign-out-everywhere

### Fixed

- fix(api): P4 cleanup batch — chunk-id content hash, lesson echo gate, proportional Latin penalty, corpus-scoped RAG keys, history char cap (A20-A25)
- fix(api): adopt the tracked env-gate contract -- NON_PRODUCTION_ENVS with named CI lanes
- fix(api): align the served OpenAPI contract with runtime behaviour
- fix(api): burn pending verification codes when a new one is issued
- fix(api): close the check-then-insert race class; reap orphaned AI jobs
- fix(api): close two moderation false negatives and cover the chat routes
- fix(api): commit the NFC-normalised red-team dataset; raise the SQLite busy timeout to 15s
- fix(api): converge create_all under concurrent multi-worker boot
- fix(api): derive the school analytics day window in Asia/Dhaka
- fix(api): drop an unused variable the new RUF059 rule caught
- fix(api): emit SSE heartbeat comments so silent streams survive proxy timeouts
- fix(api): gate evals on hybrid retrieval, de-tautologize golden set, precompute BM25 trigrams, single-pass redteam (A13, A8, A18)
- fix(api): harden authentication, session end and abuse limits
- fix(api): impersonation revocation fails closed when cache is down (F-08)
- fix(api): indexable assignment membership; /assignments/mine no longer loses work
- fix(api): issue verification codes to invited school staff
- fix(api): let a student clear their subject focus
- fix(api): make account erasure complete and MFA binding unreachable from a stolen token
- fix(api): make login lockout and MFA step-up burn atomic
- fix(api): make question-paper marks, difficulty buckets and integer parsing truthful
- fix(api): make the account export complete
- fix(api): one weak-chapter rule, a survivable mastery rollup and content-verified images
- fix(api): rate-limit /auth/change-password
- fix(api): record an explicit auth decision on every public operation
- fix(api): redact exception tracebacks in logs
- fix(api): remove the dead 'answer is None' regeneration branch (A25)
- fix(api): render the tenancy EXISTS probe with the subquery idiom
- fix(api): repair corrupted Bengali in tutor prompts, feedback IDOR, dead code
- fix(api): repair the provider-latency import placement broken by tooling
- fix(api): repair the retrieval evaluation's coverage-gate call
- fix(api): restore middleware_stack and circuit_breaker to last-green versions
- fix(api): restore the documented build_limiter patch seam in create_app
- fix(api): rotate token epoch on password change/reset — sessions revoke (F-05)
- fix(api): ruff format circuit_breaker
- fix(api): ruff format middleware_stack
- fix(api): scope chapter-content writes to the author's school
- fix(api): serialise AiJob cancellation against its own DB sections
- fix(api): serve the configured corpus and the Dhaka day in the Learn flow
- fix(api): stop the WAL pragma race killing multi-worker SQLite boots
- fix(api): strip photo metadata before an image reaches the model provider
- fix(api): the two parity contracts the submission-authority rows bent
- fix(api): tie the quiz ceilings to one bound so an assignment stays submittable
- fix(api): unify the error envelope — every raise carries a machine code
- fix(api): vision-honest refusal for openai, max_output_tokens cap, transport retries (A10, A9, A16)
- fix(api): wall school-less staff into the shared default school (F-04)
- fix(api): wave-0 audit remediations -- pii gate, chat pool pin, gitleaks anchor, stale-deploy guard
- fix(api): wave-1a hardening -- env gate denylist, mail quota, atomic counters, quiz submit gate, screening, session renewal
- fix(api,web): audit remediations — breaker recovery, MFA/chat rate limits, CORS PATCH, model-refusal honesty, test runner
- fix(auth): bind JWTs to an issuer and audience
- fix(auth): hash passwords with Argon2id and upgrade legacy hashes on login
- fix(auth): redeem single-use codes with a compare-and-set, not a read-then-write
- fix(auth): unblock login on web and APK (MFA step-up, unauth resend, proxy/APK errors)
- fix(ci): commit the k6 namespace-share fix; regenerate the CHANGELOG
- fix(ci): exempt changelog-regenerating commits by changed paths, not subject text
- fix(ci): green the pipeline — security bumps, k6 on the compose network, Linux visual skip, tracing start
- fix(ci): make the Android gate runnable and cover the new commits
- fix(ci): make the doc-path guard cover the classes of path it claims to
- fix(ci): make the lockfile guardrail deterministic
- fix(ci): pin every action to a commit SHA and scope registry permission
- fix(ci): pin sbom-action to the real v0.20.11 commit
- fix(ci): pin the CodeQL actions to a commit, not a re-pointable tag object
- fix(ci): prettier-format the web sources; drop the digest script's shebang
- fix(ci): repair two gates that could not fail, and stop the impossible redis bump
- fix(ci): resolve README links portably so the docs guard works on Linux
- fix(ci): serialise release and deploy runs per git ref
- fix(ci): syft attaches its own artifact; the upload carries python only
- fix(ci): syft for the web SBOM; regenerate the review sheet and CHANGELOG
- fix(ci): the Android build needs JDK 21, not 17
- fix(ci): trim the trailing whitespace pre-commit found in vercel-deploy.yml
- fix(ci): unblock Dependabot PRs and name the Vercel credential failure (#9)
- fix(ci): upgrade setuptools before pip-audit; refresh lock to current resolution
- fix(db): reconcile ORM/migration drift so alembic check passes
- fix(db): the answer_log constraint contradicted the API's own sentinel
- fix(encoding): add .gitattributes and repair three encoding defects
- fix(i18n): put the parent digest and the printed papers in Bangla, and correct five copy defects
- fix(load): stop the smoke gate failing when the rate limiter works
- fix(mobile): drop the double hyphen AAPT2 rejects in the Bengali label comment
- fix(mobile): make the Android manifest parseable, so the project can build
- fix(ops): make monitoring real, bound every service, drill the rollback, run the load gate
- fix(ops): make the proxy-trust contract hold, and machine-check it
- fix(ops): pin images by digest, make monitoring real, scan release artifacts
- fix(ops): stop publishing the API on a random host port, and make the release gate real
- fix(pdf): enable Bengali complex-script shaping in PDF renderers
- fix(rag): framing-plane coverage, cross-script gate resolution, in-corpus weighting
- fix(rag): locative reclassification + short-token roman guard
- fix(rag): roman-lane floor, edit-similarity rank, MRR unit, trailing newline
- fix(rag): runtime prompt-injection screening at the query boundary
- fix(release): attest provenance into the GitHub store; real action pin
- fix(release): authenticate the attestation verifier against GHCR
- fix(release): digest-pin the 1.29 runtime
- fix(release): log in to GHCR before Trivy pulls the release digests
- fix(release): nginx 1.29-alpine runtime + apk upgrade for the scan gate
- fix(release): pass GHCR credentials to the Trivy container
- fix(safety): Bengali red-team coverage, nukta-ya injection gap, real-model eval leg
- fix(sec): refuse unsafe production defaults at boot
- fix(sec): stop serving the OpenAPI reference in production
- fix(security): close the S-011/S-012/F-142 gaps — revocable sessions, TOTP account throttle, erasure re-auth
- fix(tests): make the teacher-jobs rate-limit test deterministic
- fix(tests): make the two new UI tests independent of ambient state
- fix(tests): the production pii happy path opts out of plaintext storage
- fix(tests): the standalone pii validator test meets the new plaintext contract
- fix(web): add the language pin the import promised, and unbreak main
- fix(web): clear footer from bottom nav + cut a round-trip from login
- fix(web): clear the two WCAG AA failures axe found on the tutor screen
- fix(web): close the defects the restored E2E suite caught
- fix(web): close-JSDoc sequence inside edge-proxy comment broke Vercel TS build
- fix(web): configurable production API origin via edge proxy (FE-01)
- fix(web): follow-up chips re-ask the question, not their own phrase
- fix(web): guarantee minimum gap between stacked page sections
- fix(web): guard the tutor turn, bound stalled requests and clear data on sign-out
- fix(web): honour the ARIA contracts — Segmented is a toggle group, workspace tabs get the APG model, SW updates are waiting-first
- fix(web): invalidate study caches after quiz submit and learn-progress writes
- fix(web): key the create-grid list items (same pattern as TeacherHomePage)
- fix(web): key the quick-create list items, not their inner buttons
- fix(web): language switch re-renders in place instead of remounting the tree
- fix(web): let an anonymous visitor change the interface language
- fix(web): localize consent/invite copy, theme icon sync, error states, icon cleanup
- fix(web): make the ARIA roles keep their keyboard promises
- fix(web): make the Vercel security headers actually apply (routes → rewrites) (#60)
- fix(web): make the register screen's email-verification step usable
- fix(web): migrate vercel.json from legacy routes to rewrites
- fix(web): notification panel no longer clipped off the left edge
- fix(web): raise three status tokens to the WCAG AA contrast minimum
- fix(web): recover from page errors, report load failures, and never show another child's data
- fix(web): report a dead API origin accurately, not as a busy server (#14)
- fix(web): route /api/* explicitly to the edge proxy function
- fix(web): satisfy the zero-warning lint gate on the wave-1b batch
- fix(web): say the backend is down, not that the app has none
- fix(web): share the login photo backdrop with Get Started; document Capacitor origins
- fix(web): ship the CSP the code claimed, and bound the edge proxy
- fix(web): stop rendering remote images in answers and announce each answer once
- fix(web): stop reporting states the code never computed
- fix(web): stop showing failures as facts, and read API timestamps as UTC
- fix(web): stop the service worker caching error pages as the app shell
- fix(web): wave-1b client trust batch -- session renewal, quiz durability, honest empty states, SSE reset
- fix: audit remediation waves 2-4 -- the data layer ages, the gates run, the polish lands
- fix: close the full audit register — atomicity, envelope, a11y, ops; clear all 42 advisories (#57)
- fix: complete admin password-change flow, tutor typo gate, roster-scoped stats, quiz distractors, i18n
- fix: land the verified remediation on current main (CORS-adjacent, budget, UI states)
- fix: resolve mypy 2.4.0 type errors in teacher/school/common/weakness

### Security

- security(school): bound staff invite codes to a lifetime

### Performance

- perf(api): offload sync DB/Redis segments off the event loop in async AI paths
- perf(api): one-row tenancy probe, SQL roster paging, grouped school stats
- perf(web): batch streamed tokens; ship the Modal primitive where it belongs

### Changed

- refactor(api): bring TutorService.ask/ask_stream down from grade E
- refactor(api): extract the GDPR export/erasure bodies into services/gdpr.py
- refactor(api): one pagination contract module (M-08)
- refactor(web): one contract and one implementation per concept
- refactor(web): teacher pages join the shared query cache (H-04) + honest coverage gates (H-03)
- refactor(web): use one data-fetching path in the admin centre and the paper review panel

### Build and dependencies

- build(api): configure deptry for the src layout
- build(api): turn on mypy strictness per flag, with a written plan to the rest
- build(api): widen the ruff rule set from 5 families to 15, fixing what it found
- build(ci): add guardrails for coverage, migration drift, secrets and Bangla
- build(ci): let the changelog check tolerate its own regeneration commit
- build(deps): add Dependabot config for all four ecosystems
- build(web): add type-aware ESLint and fix the 175 findings it found
- build: lock the dependency set, pin the base image, and attest what ships

### CI/CD

- ci: add CI-gated Vercel production deploy workflow
- ci: add concurrency to api CI, fix eval-gate header, retire sanity workflow
- ci: bound job runtimes and harden release/deploy workflows
- ci: gate a release on a successful CI run for the tagged commit
- ci: hermetic import-time settings patch + step-isolated migration DBs
- ci: require a real 200 before calling a web deploy healthy
- ci: run the skipped Redis and Postgres paths and enforce the hook set

### Documentation

- docs(audit): record the merge and live-production outcome
- docs(i18n): give the Bangla copy review something to review, and keep it current
- docs(ops): record the API-origin rotation that logged everyone out
- docs(playstore): correct the store answers against this tree
- docs(qa): publish the 2026-10-16 audit report; refresh the lockfile within its ranges
- docs(qa): publish the 2026-10-17 QA record and archive its predecessor
- docs(qa): record the 2026-10-17 deployment and how it was verified
- docs(qa): record the CI evidence and the two honest notes in the record
- docs(qa): record the CI-found defects and the exit-gate assessment in the report
- docs(qa): record the explicit Vercel redeploy and the 61-check role-level live test
- docs(qa): record the fully green CI run and the final commit list
- docs(qa): record the post-merge CI evidence and the live Dependabot result
- docs(qa): record the registration-backdrop change and its deployment
- docs(qa): record the role-based acceptance run and the live deployment
- docs: add 2026-10-06 QA audit and final certification reports
- docs: add a CHANGELOG generated from git history, and a check that keeps it honest
- docs: add final QA report for 2026-10-07 UAT completion
- docs: correct stale facts and move point-in-time reports to the archive
- docs: phase-2 CI/CD pipeline execution record (v0.9.2 shipped through full pipeline)
- docs: pin the deploy host key, make the quick starts real, and repair script hygiene
- docs: purge session-report accumulation, rewrite README, add docs index
- docs: record Vercel sync verification + fix git-push auto-deploy (root dir apps/web)
- docs: record final v0.9.2 live sync (tunnel host amd-reproduction-clips-cricket)
- docs: record the live enablement and fix the token rotation procedure
- docs: regenerate CHANGELOG
- docs: regenerate CHANGELOG for the branch commit
- docs: regenerate CHANGELOG for the current batch
- docs: regenerate CHANGELOG to cover the vercel.json headers fix branch
- docs: regenerate the CHANGELOG for the 2026-10-17 audit fixes
- docs: regenerate the CHANGELOG for the CI-format fixes
- docs: regenerate the CHANGELOG for the CI-greening branch
- docs: regenerate the CHANGELOG for the CI-greening follow-ups
- docs: regenerate the CHANGELOG for the QA-record amendment
- docs: regenerate the CHANGELOG for the RAG retrieval rework
- docs: regenerate the CHANGELOG for the acceptance-testing fixes
- docs: regenerate the CHANGELOG for the audit remediation branch
- docs: regenerate the CHANGELOG for the branch's final commits
- docs: regenerate the CHANGELOG for the delivery record
- docs: regenerate the CHANGELOG for the deployment record
- docs: regenerate the CHANGELOG for the env-parity registration
- docs: regenerate the CHANGELOG for the injection screen
- docs: regenerate the CHANGELOG for the locative reclassification fix
- docs: regenerate the CHANGELOG for the post-merge CI record
- docs: regenerate the CHANGELOG for the redeploy record
- docs: regenerate the CHANGELOG for the register-backdrop change
- docs: regenerate the CHANGELOG for the roman-lane fix
- docs: regenerate the CHANGELOG for the scripts commit
- docs: regenerate the CHANGELOG for the test and QA-record commits
- docs: regenerate the CHANGELOG for this branch's commits
- docs: regenerate the CHANGELOG with gen_changelog.py
- docs: ship the bundled font's licence, third-party notices, contributing guide

### Tests

- test(api): CI parity for the wave-2/3/4 batch -- ruff, sbom, seeder
- test(api): autocommit the raw fixture connections in new-tables deletion tests
- test(api): cover school admin fallbacks and tenant guards
- test(api): erasure-fk fixture recognises the parity env var (BGPT_TEST_DATABASE_URL)
- test(api): pin both nukta-ya encodings in the injection screen (M-19)
- test(api): seed the ai_jobs row directly — no background writer in the deletion test
- test(api): the submission-gate seeder runs on both engines
- test(e2e): regenerate teacher-home dark baselines after the brand-solid contrast fix
- test(e2e): reshape the CSV perf budget to measure typing latency, not driver mechanics
- test(e2e): tolerate measured rasterisation variance (2% -> 5%) + regenerated teacher baselines after the contrast fix
- test(ops): register ALERT_EMAIL_TO with the env-parity guard
- test(school): cover the aggregation routes TST-04 flagged as unexercised
- test(tenancy): cover school dashboard routes across two tenants
- test(web): assert the changed behaviour instead of the old literals
- test(web): cover the routing table and the password-reset page
- test(web): drop remaining plan-tracker tags from suite titles
- test: true Postgres parity + restore the Playwright E2E layer to main

### Maintenance

- chore(api): remove unresolvable plan-tracker tags from comments
- chore(ci): add the supply-chain and secret-masking checks, and document the pipeline
- chore(deps): clear all 42 known advisories in the pinned set
- chore(docs): regenerate the native-review sheet
- chore(ops): make the load probe usable against strict stacks, and record what a fresh host needs
- chore(release): v0.9.3
- chore(scripts): make the shebang executable real for the five scripts that have one
- chore(security): allowlist the reviewed ASCII-art hit in the full-history secret scan
- chore(tests): park orphan specs that pin contracts not yet built
- chore(web): repoint /api proxy to current tunnel host (quick-tunnel rotation)
- chore: archive the stray root QA record; SBOM installs before it validates
- chore: close the low-severity register — hot-path indexes, dead code, XFF spoofing, env parity
- chore: code honesty - unused args, un-typed db params, inert suppressions, stale comments
- chore: ignore Playwright MCP tool artifacts; regenerate the CHANGELOG
- chore: merge main and regenerate the CHANGELOG
- chore: regenerate CHANGELOG; format straggler; final CI/README truth for the e2e + coverage gates
- chore: regenerate the CHANGELOG
- chore: regenerate the CHANGELOG after merging main
- chore: regenerate the CHANGELOG and the native-review sheet for the train
- chore: regenerate the CHANGELOG for the CI coverage gate
- chore: regenerate the CHANGELOG for the two mobile build fixes
- chore: remove the resurrected smoke script; prettier the wave-1b sources
- chore: satisfy the two CI guardrails main added after this branch's baseline
- fmt: ruff format teacher.py _room_counts

### Style

- style(api): format the new tutor seam tests
- style(api): reformat SchoolInvite claim call
- style(api): ruff format four test files (format-gate drift)
- style(api): ruff format mock provider and lesson plan prompt
- style(web): format the new progress-bar test (prettier gate in CI)
- style(web): give the registration screen login's photo backdrop
- style: ruff format the wave-0 test additions
- style: satisfy the repository's own pre-commit hooks

### Other

- Audit remediation, round 2: 38 findings closed across backend, privacy, auth and UX (#10)
- Full engineering audit + remediation: 47 findings fixed, 0 open (#1)
- Merge branch 'main' into chore/supply-chain-checks
- Merge branch 'main' into docs/native-review-sheet
- Merge branch 'main' into feat/schema-invariants
- Merge branch 'main' into fix/account-lifecycle-integrity
- Merge branch 'main' into fix/android-login-api-origin
- Merge branch 'main' into fix/flaky-rate-limit-test
- Merge branch 'main' into fix/honest-ui-states
- Merge branch 'main' into fix/image-metadata-stripping
- Merge branch 'main' into refactor/web-contracts
- Merge pull request #15 from tanviruchahs2580/audit/2026-10-16-live-verification
- Merge pull request #16 from tanviruchahs2580/docs/2026-10-16-live-outcome
- Merge pull request #17 from tanviruchahs2580/docs/2026-10-16-live-enablement
- Merge pull request #18 from tanviruchahs2580/qa/full-audit-hardening
- Merge pull request #22 from tanviruchahs2580/qa/2026-10-17-audit-hardening
- Merge pull request #24 from tanviruchahs2580/docs/2026-10-17-deployment-record
- Merge pull request #25 from tanviruchahs2580/docs/2026-10-17-vercel-redeploy
- Merge pull request #26 from tanviruchahs2580/feat/rag-retrieval-quality
- Merge pull request #61 from tanviruchahs2580/fix/audit-remediation-2026-10-23
- Merge pull request #67 from tanviruchahs2580/feat/android-play-store-release
- Merge pull request #71 from tanviruchahs2580/fix/image-metadata-stripping
- Merge pull request #74 from tanviruchahs2580/feat/schema-invariants
- Merge pull request #77 from tanviruchahs2580/fix/codeql-action-pin
- Merge pull request #81 from tanviruchahs2580/fix/concurrency-probe-verified-account
- Merge pull request #84 from tanviruchahs2580/fix/audit-2026-10-27-wave1b
- Merge pull request #88 from tanviruchahs2580/fix/audit-2026-10-27-wave2
- Merge pull request #90 from tanviruchahs2580/chore/release-0.9.3
- Merge pull request #91 from tanviruchahs2580/ci/release-attestation-login
- Merge remote-tracking branch 'origin/chore/supply-chain-checks' into merge-train2
- Merge remote-tracking branch 'origin/docs/native-review-sheet' into merge-train2
- Merge remote-tracking branch 'origin/fix/account-lifecycle-integrity' into merge-train2
- Merge remote-tracking branch 'origin/fix/android-login-api-origin' into merge-train2
- Merge remote-tracking branch 'origin/fix/flaky-rate-limit-test' into merge-train2
- Merge remote-tracking branch 'origin/fix/honest-ui-states' into merge-train2
- Merge remote-tracking branch 'origin/fix/load-gate-throttle' into merge-train2
- Merge remote-tracking branch 'origin/refactor/web-contracts' into merge-train2


## v0.9.2 - 2026-09-15

### Fixed

- fix(api): production-boot guard + Bangla input-boundary NFKC + hermetic tests
- fix(web): repoint /api proxy at live tunnel URL (live site was 502)

### Documentation

- docs: WAVE-5 mobile repair record (v0.9.1) — audit, fixes, pipeline evidence
- docs: enterprise QA audit evidence (2026-09-15) + ADR/architecture/ops records

### Maintenance

- chore(gitignore): exclude local mailpit TLS dir and production env file
- chore(release): v0.9.2 — live-hardening patch release
- chore(repo): move G3 seed script into scripts/, drop tracked DB backup blob


## v0.9.1 - 2026-09-13

### Fixed

- fix(web): WAVE-5 mobile responsive repair — topbar overflow, staff nav, snapshot squeeze (release 0.9.1)

### Documentation

- docs: WAVE-4 v0.9.0 pipeline + release record (CI 6/6 green, GHCR published, live verified)
- docs: fixed cross-domain demo credentials (student/teacher/parent @demo.com) + verification evidence

### Maintenance

- chore(web): ignore .vercel local project link dir

### Deployment

- deploy(web): Vercel production deployment — SPA + /api proxy rewrite (docs: deploy record)


## v0.9.0 - 2026-09-13

### Added

- feat(web): WAVE-4 national-scale brand & landing renovation — Shapla Book mark, ambient backgrounds, split landing (release 0.9.0)


## v0.8.1 - 2026-09-13

### Added

- feat(web): WAVE-3 visual renovation — premium buttons, motion, alignment (release 0.8.1)


## v0.8.0 - 2026-09-13

### Added

- feat(web): UI/UX polish wave-2 + teacher dashboard redesign, release 0.8.0

### Documentation

- docs: pipeline + release record for v0.7.0 (CI green, GHCR published, live verified)


## v0.7.0 - 2026-09-12

### Added

- feat(enterprise): modular bootstrap plus debt remediation, full CI green
- feat(web): world-class UI/UX renovation (WP-01 to WP-12)

### Fixed

- fix(ci): align tests with intentional health/SMTP/stream behavior, document metrics env
- fix(ci): drop unsupported pip-audit --fail-on flag
- fix(ci): smoke via openapi paths; trivy fail on fixable only
- fix(ci): use real trivy 0.58.0 image for vuln gate
- fix(docker): apt upgrade base layer so trivy gate stays green
- fix(infra): gate create_all only for postgres prod, keep sqlite for tests
- fix(security): remediation master prompt P0-P2 — F-SEC-01..04, F-PERF-01/02/04/05/06, F-DATA-01, F-SEC-05..07, F-AUTH-01/02, F-INFRA-01, baseline docs, live verified
- fix(stack): resilient nginx api proxy + analytics 401 funnel guard
- fix(tests): include SMTP in prod settings helper for PII guard
- fix(web): stop instant logout after login on transient failures

### Maintenance

- chore(release): bump version to 0.7.0


## v0.6.2 - 2026-09-09

### Fixed

- fix(tests): dynamic version assertion for health check (v0.6.2)


## v0.6.1 - 2026-09-09

### Fixed

- fix(i18n): Bangladesh Academy-standard Bangla — universal Noto Sans Bengali (v0.6.1)

### Documentation

- docs: final CI/CD report v0.6.0 — blueprint implementation release


## v0.6.0 - 2026-09-09

### Added

- feat(api): wave 2 — generators, notifications, ai_jobs, persistent entities
- feat(web): wave 2 — school dashboard, notification bell, CreateHub, i18n + fixes

### Fixed

- fix: minor fixes and test updates

### Documentation

- docs: final CI/CD execution report for release v0.5.0

### Maintenance

- chore(release): v0.6.0 — version bump + blueprint gap matrix


## v0.5.0 - 2026-09-08

### Added

- feat(0.1): gemini provider latency+usage logging; pooled client
- feat(0.2): mock leak guard test — system prompt never leaked (AUD-01)
- feat(0.3): markdown+KaTeX rendering — SafeMarkdown in tutor+learn, XSS guard, vitest
- feat(0.4): postgres pool config + pg_backup script, alembic drill on pg16
- feat(0.5): config hardening — gemini/CORS checks + negative prod test
- feat(0.6): observability — Sentry (api+web) + request_id in logs + Grafana dashboard
- feat(0.7): smoke.sh automated smoke + rollback doc (staging pending server)
- feat(1.1): dashboard/summary + Continue + Recommendation v1

### Fixed

- fix(api): FK-complete account deletion (DELETE /users/me)
- fix(api): ship knowledge-graph JSON and Bengali PDF font in the wheel
- fix(web): download the data export with the session token
- fix(web): merge tutor stream placeholder instead of rendering the answer twice

### Documentation

- docs(progress): BUG-4 narrative in Phase H entry and evidence log
- docs(progress): Phase H v0.5.0 finalization entry; honest gate headers
- docs(progress): S0.1 live verified with gemini (key in .env, not committed)
- docs(progress): update S0.1/S0.2 done with evidence
- docs(progress): update S0.3 commit hash
- docs(progress): update S0.4 hash
- docs(progress): update S0.5 hash
- docs(progress): update S0.6 hash
- docs(progress): update S0.7 hash
- docs(progress): update S1.1 hash
- docs(reports): S0 stage report + interim final report (3/64 steps)
- docs(reports): S0.1 live gemini verified, key in .env gitignored per SOP
- docs(reports): update S0 report + final report for S0.4-0.5
- docs(reports+progress): S0 G0 code complete (7/7), gemini live, S0.6/0.7 done
- docs: final CI/CD execution report for release v0.4.0

### Maintenance

- chore(release): v0.5.0 — version sync + README status
- chore(repo): track manifest PWA icons; ignore Capacitor scaffolds and scratch font dir

### Style

- style(api): ruff format S5/S6 files that predate the CI formatter

### Other

- commit all change following SOP and SWE best practices strictly


## v0.4.0 - 2026-09-03

### Added

- feat(api): v0.3 product features + AUD-01 fix, version 0.4.0
- feat(ops): concurrency probe + k6 tutor load script; env examples for invites/chat/safety
- feat(web): v0.4 UI — AppShell, i18n, PWA, student pages + bug fixes

### Fixed

- fix: mypy CursorResult cast for atomic quiz claim (CI typecheck gate)
- fix: post-build validation round - races, SAST, supply-chain, headers, hermetic tests

### CI/CD

- ci: vitest unit-test gate in web job; compose env for v0.3 services

### Documentation

- docs: CD executed to GHCR publish (v0.2.1) - monitoring/caddy/fresh-clone evidence; L6-L7 fixes recorded
- docs: final enterprise validation report - verdict B (production ready with documented limitations)
- docs: v0.3/v0.4 execution, validation, audit, roadmap and launch-readiness reports

### Maintenance

- chore(release): README status v0.4.0; ignore local live-test evidence


## v0.2.1 - 2026-08-26

### Added

- feat: NCTB acquisition + Bijoy-to-Unicode pipeline + real-corpus RAG integration
- feat: NCTB corpus wiring — sources inventory, config switch, provenance artifacts
- feat: enterprise hardening v0.2.0 — gap plan B1–B19 executed & verified
- feat: v0.2.1 - live Gemini verification & deployable-stage fixes

### Fixed

- fix(cd): lowercase GHCR image paths - repository names must be all-lowercase
- fix(cd): restore REGISTRY env for GHCR login
- fix(ci): postgres smoke fixture — PID-scoped database name (no xdist dependency)
- fix(ci): postgres smoke — create scratch database via raw psycopg (strip driver suffix)
- fix: real-corpus tests skip unless normalized chunk files exist (clean-env verified)

### Documentation

- docs: NCTB RAG architecture + data pipeline + final production audit (traceability RAG-001..046)
- docs: final delivery report — Phase 8 complete, v0.1.0-rc1 staged (67 tests, all CI gates green)
- docs: final enterprise report v0.2.0 — B1–B19 closure matrix, evidence, limitations
- docs: verified gap analysis + full deployment plan (B1-B19, ordered phases, complete parameter checklist)


## v0.1.0-rc1 - 2026-08-25

### Added

- feat: JWT auth, ownership enforcement, teacher class analytics
- feat: React web dashboard (apps/web) + CI web build job
- feat: admin RBAC, rate limiting, body-size guard, CI-verified container
- feat: observability, Alembic migrations, evaluation harness
- feat: parent dashboard with scoped child linkage
- feat: quiz engine, student profiles and progress tracking
- feat: scaffold API service with health endpoints, provider layer, CI
- feat: secure tutor endpoint, Prometheus metrics, self-service profile API
- feat: student domain core - curriculum ingestion, Bangla BM25 retrieval, tutor endpoint

### Fixed

- fix: correct env var name ENV and README import path

### CI/CD

- ci: exempt .env.example from tracked-env sanity check
- ci: fix smoke import path after removing eager package app export
- ci: upgrade setuptools on runners to clear PYSEC-2026-3447 audit finding

### Documentation

- docs: MIT license, API reference, ops runbook, README/architecture Phase 8
- docs: add final enterprise validation report (57 tests, 0 vulns, release candidate verdict)

### Maintenance

- chore: initialize repository
