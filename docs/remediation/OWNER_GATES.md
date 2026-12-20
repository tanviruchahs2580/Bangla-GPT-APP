# Owner gates — decision memos (Master Plan §11)

One line each: decision needed, recommended default, blocked WPs. Nothing here was decided by the agent.

| Gate | Decision | Recommended default | Waiting WPs | Status 2026-12-18 |
|---|---|---|---|---|
| G-01 | Hosting vendor/region/budget | Managed PG18+OpenSearch+Valkey in nearest PDPO-compliant region; BD-local if counsel requires in-country children's data | WP-10, WP-11 | BLOCKED — no cloud credentials/choice |
| G-02 | NCTB textbook licence/MoU | Written permission classes 6–10 (2026), internal processing, no redistribution, attribution | WP-20→22 | BLOCKED — Class-6 2025 sources acquired earlier under recorded `permitted_restricted`; display rights `not_confirmed` |
| G-03 | DPIA owner + counsel | Name both before any pilot with real children | WP-70 | BLOCKED — draft `READY_FOR_SIGNATURE`, unsigned |
| G-04 | LLM vendors, no-training tier, keys, DPAs | Gemini primary + OpenAI fallback, paid no-training tiers, signed DPAs | WP-01, WP-70 | BLOCKED — no provider keys on this host |
| G-05 | Production change approvals | Approve each prod action from written runbook steps | WP-02, WP-11 | BLOCKED — no prod access from here |
| G-06 | Child-safety copy + helpline 1098 | Add 1098 only after child-protection professional review | WP-43 | BLOCKED — pinned ১৬২৬৩/৯৯৯ untouched |
| G-07 | Eval baseline changes | Approve re-baselines only with full metric diff | WP-03, WP-52 | PARTIAL — 2026-12-18 identity-only regen (prompt v3 lines; metrics byte-identical, diff in LEDGER); corpus-rebuild re-baseline (WP-22) still needs approval |
| G-08 | Quality/latency/cost/DR targets | Adopt plan §7.14; RPO 15m/RTO 4h; set cost-per-answer ceiling | WP-21, 41–43, 63, 80, 82 | BLOCKED — needs owner sign-off |
| G-09 | Pilot scope | Student tutor + teacher review only; other roles behind flags | WP-64, WP-71 | BLOCKED |
| G-10 | Push/review policy for agent PRs | Standing approval: push `remediation/*`, draft PRs; owner review before merge; automerge only after approval | WP-00, WP-15, every PR | REQUESTED in ledger; no push performed this session |
| G-11 | Annotation workforce/budget | ≥2 subject teachers per subject for G1–G3, paid per item | WP-21, WP-50, WP-51 | BLOCKED — instrument exists, no human labels |
| G-12 | GPU/self-host vs managed APIs | Decide after WP-31/32 measurements; default managed | WP-31, WP-32 | BLOCKED |
