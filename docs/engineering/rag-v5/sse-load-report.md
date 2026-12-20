# SSE concurrent streaming load — evidence (2026-12-13)

Tool: `apps/api/scripts/load_sse.py` against a local uvicorn server
(single worker, mock LLM provider, disposable PostgreSQL database,
bundled sample corpus via test-mode settings). This measures app-layer
concurrency/queueing only — a real provider's TTFT will dominate in
production and is not measured here.

## Runs

| Config | Wall | OK | First-event p50/p95/max | Total p50/p95/max |
|---|---|---|---|---|
| 1 user × 1 turn (smoke) | 0.7s | 1/1 | 72/72/72 ms | 91/91/91 ms |
| 2 users × concurrency 2 × 1 turn | 0.9s | 2/2 | 115/115/115 ms | 158/158/158 ms |
| 6 users × concurrency 12 × 3 turns | 2.2s | 18/18 | 249/339/339 ms | 383/423/423 ms |

Zero failed turns in the final runs. First-event latency grows with
concurrency (72ms → ~250ms p50 at 12-way concurrency) but stays inside
the provider-dominated budget; no queueing blow-up at this scale.

## Harness bug found during measurement (recorded to prevent misdiagnosis)

The first concurrent runs all timed out at 120s. Root cause was the
load runner itself: the uvicorn subprocess's stdout was an unread PIPE,
which filled with access logs and deadlocked the server. Redirecting
server output to a file fixed every run. The application was never the
bottleneck in those failures — a useful warning against diagnosing
concurrency from a broken harness.

## Caveats

- Mock provider streams instantly; production TTFT is provider-bound.
- Single uvicorn worker; production runs gunicorn workers (per-worker
  in-memory index — see the pgvector lane for the shared-store path).
- Disposable local Postgres, one machine; no network latency.
- 18 turns is a smoke-scale probe, not a soak test. Re-run with
  `--users/--concurrency/--turns` scaled up before any capacity claim.
