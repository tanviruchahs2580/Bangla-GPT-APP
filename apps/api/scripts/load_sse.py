#!/usr/bin/env python
"""Concurrent SSE streaming load probe (operator tooling, offline).

Drives POST /tutor/conversations/{id}/messages/stream from many threads
against a running API (mock provider + disposable DB recommended) and
reports first-event latency percentiles and error counts. It creates
``load{i}@example.test`` accounts in the target database — run it only
against disposable environments, never production.

Usage:
    python scripts/load_sse.py --base-url http://127.0.0.1:8791 \
        --users 6 --concurrency 12 --turns 3

Exit codes: 0 = all turns completed, 1 = any turn failed, 2 = usage/setup.
"""

from __future__ import annotations

import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

_PASSWORD = "LoadProbe123!"  # noqa: S105 - disposable probe accounts on disposable DBs only
_QUESTIONS = (
    "কোষ কী?",
    "ভগ্নাংশ কী?",
    "সালোকসংশ্লেষণ কী?",
)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(pct / 100 * len(ordered)))
    return ordered[idx]


def _auth_headers(client: httpx.Client, email: str) -> dict[str, str]:
    res = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": _PASSWORD,
            "name": "Load Probe",
            "role": "student",
            "guardian_consent": True,
            "class_level": 6,
        },
    )
    if res.status_code not in (200, 201, 409):
        raise RuntimeError(f"register {email}: {res.status_code} {res.text[:200]}")
    login = client.post("/auth/login", json={"email": email, "password": _PASSWORD})
    if login.status_code != 200:
        raise RuntimeError(f"login {email}: {login.status_code} {login.text[:200]}")
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _run_worker(base_url: str, index: int, turns: int, results: list) -> None:
    email = f"load{index}@example.test"
    try:
        with httpx.Client(base_url=base_url, timeout=120.0) as client:
            headers = _auth_headers(client, email)
            conv = client.post("/tutor/conversations", json={}, headers=headers)
            conv.raise_for_status()
            conv_id = conv.json()["id"]
            for turn in range(turns):
                question = _QUESTIONS[turn % len(_QUESTIONS)]
                started = time.perf_counter()
                first_event_at: float | None = None
                events = 0
                with client.stream(
                    "POST",
                    f"/tutor/conversations/{conv_id}/messages/stream",
                    json={"message": question},
                    headers=headers,
                ) as response:
                    if response.status_code != 200:
                        raise RuntimeError(
                            f"stream turn: {response.status_code} {response.read()[:300]!r}"
                        )
                    for line in response.iter_lines():
                        if line.startswith("data:") or line.startswith("event:"):
                            if first_event_at is None:
                                first_event_at = time.perf_counter()
                            events += 1
                total = time.perf_counter() - started
                results.append(
                    {
                        "user": index,
                        "turn": turn,
                        "ok": events > 0,
                        "ttfe_ms": ((first_event_at or started) - started) * 1000,
                        "total_ms": total * 1000,
                        "events": events,
                    }
                )
    except Exception as exc:  # recorded, never swallowed silently
        results.append(
            {
                "user": index,
                "turn": -1,
                "ok": False,
                "ttfe_ms": 0.0,
                "total_ms": 0.0,
                "events": 0,
                "error": f"{type(exc).__name__}: {exc}"[:300],
            }
        )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    base_url = "http://127.0.0.1:8791"
    users, concurrency, turns = 6, 12, 3
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--base-url" and i + 1 < len(args):
            i += 1
            base_url = args[i]
        elif arg == "--users" and i + 1 < len(args):
            i += 1
            users = int(args[i])
        elif arg == "--concurrency" and i + 1 < len(args):
            i += 1
            concurrency = int(args[i])
        elif arg == "--turns" and i + 1 < len(args):
            i += 1
            turns = int(args[i])
        else:
            print(f"usage error: unexpected argument {arg!r}", file=sys.stderr)
            return 2
        i += 1

    results: list[dict] = []
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=max(concurrency, 1)) as pool:
        futures = [pool.submit(_run_worker, base_url, idx, turns, results) for idx in range(users)]
        for fut in futures:
            fut.result()
    wall = time.perf_counter() - started
    ok = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    ttfe = [r["ttfe_ms"] for r in ok]
    totals = [r["total_ms"] for r in ok]
    print(
        f"SSE load: users={users} concurrency={concurrency} turns/user={turns} "
        f"wall={wall:.1f}s ok={len(ok)} failed={len(failed)}"
    )
    if ok:
        print(
            f"  first-event ms: p50={_percentile(ttfe, 50):.0f} "
            f"p95={_percentile(ttfe, 95):.0f} max={max(ttfe):.0f} "
            f"(mean={statistics.mean(ttfe):.0f})"
        )
        print(
            f"  total ms:       p50={_percentile(totals, 50):.0f} "
            f"p95={_percentile(totals, 95):.0f} max={max(totals):.0f} "
            f"(mean={statistics.mean(totals):.0f})"
        )
    for failure in failed[:10]:
        print(f"  FAILED user={failure['user']}: {failure.get('error', 'no events')}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
