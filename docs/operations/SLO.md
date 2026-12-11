# Service-Level Objectives — Bangla GPT Backend

**Status: PROPOSED (2026-12-11, Tier-2 OPS-10).** Derived from
`docs/engineering/rag-v4/slo-proposal.md` (which recorded the production
baseline as UNSCORED). Targets below are approval-ready defaults measured
from existing Prometheus signals; they become commitments only on owner
signature (§5). Alert thresholds already live in
`deploy/prometheus/alerts.yml`.

## 1. Tutor grounded-turn success

- **SLO:** ≥ 98% of non-refusal-eligible tutor turns complete with a
  grounded answer or an honest insufficient-evidence refusal (i.e. provider
  errors + 5xx ≤ 2% of tutor requests over 30 days).
- **Signal:** `HighHTTP5xxRate` (already alerting at >2%/5m);
  `bgpt_tutor_*` request counters.
- **Note:** a high insufficient-evidence rate is a product-quality signal
  (false-refusal measured 20.2% on golden v3, F-03), not an availability
  breach — track separately, never by loosening the grounding gate.

## 2. Readiness availability

- **SLO:** `/ready` (DB + index + cache ping, OPS-06) returns 200 for
  ≥ 99.9% of probes over 30 days, excluding announced maintenance.
- **Signal:** deployment healthcheck + external uptime probe (now probing
  `/ready`, see `uptime.yml` change in Tier-2 batch 5).

## 3. Backup freshness

- **SLO:** a successful backup (local + offsite) completes every 24h;
  no gap > 48h in any rolling 30 days.
- **Signal:** `bgpt_backup_last_success_timestamp` /
  `bgpt_backup_offsite_ok` textfile gauges + `BackupStale` /
  `BackupOffsiteFailing` alerts (OPS-03, 2026-12-11).

## 4. Error budget policy

- Breach of §1 or §2 in a rolling window freezes non-essential deploys
  until two consecutive green windows; security fixes are exempt.
- §3 breach pages immediately (data-loss risk outranks feature work).

## 5. Approval

Owner ____________  Date ________

Until signed, these are targets for dashboards/alerts, not contractual
commitments. Review monthly against the metrics above; adjust thresholds
only in a reviewed change that records the measurement behind the new
number.
