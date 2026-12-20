"""Fail when a configured default model shuts down within 60 days.

Run on a schedule in CI. `--today YYYY-MM-DD` overrides the reference date
(tests and rehearsals). Exit 1 lists every flagged model with its
replacement; exit 0 prints the configured defaults that were checked.

Stdlib-only by design: the guardrails CI job installs no API dependencies,
so importing Settings (pydantic) would crash there. Configured models come
from the environment (`OPENAI_MODEL`, `GEMINI_MODEL`, `GEMINI_FAST_MODEL`)
or, when unset, from the Settings defaults parsed out of config.py.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bangla_gpt_api.model_registry import MODEL_REGISTRY, shutdown_within  # noqa: E402

_FIELDS = (
    ("OPENAI_MODEL", "openai_model"),
    ("GEMINI_MODEL", "gemini_model"),
    ("GEMINI_FAST_MODEL", "gemini_fast_model"),
)


def _configured_models() -> set[str]:
    configured: set[str] = set()
    defaults: dict[str, str] = {}
    config_path = (
        Path(__file__).resolve().parents[1]
        / "src" / "bangla_gpt_api" / "config.py"
    )
    if config_path.is_file():
        text = config_path.read_text(encoding="utf-8")
        for _, field in _FIELDS:
            match = re.search(rf"^\s*{field}: str = \"([^\"]*)\"", text, re.MULTILINE)
            if match:
                defaults[field] = match.group(1)
    for env_name, field in _FIELDS:
        value = os.environ.get(env_name, "").strip() or defaults.get(field, "")
        if value:
            configured.add(value)
    return configured


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--today", default="", help="reference date YYYY-MM-DD (default: today)")
    parser.add_argument("--within-days", type=int, default=60)
    args = parser.parse_args()
    today = date.fromisoformat(args.today) if args.today else datetime.now(UTC).date()

    configured = _configured_models()
    missing = configured - {e.model_id for e in MODEL_REGISTRY}
    if missing:
        print(f"FAIL: configured model(s) absent from registry: {sorted(missing)}")
        return 1
    entries = tuple(e for e in MODEL_REGISTRY if e.model_id in configured)
    flagged = shutdown_within(args.within_days, today=today, entries=entries)
    if flagged:
        for entry in flagged:
            print(
                f"FAIL: {entry.model_id} ({entry.provider}) shuts down "
                f"{entry.shutdown_date.isoformat()} within {args.within_days} days "
                f"of {today.isoformat()}; replacement: {entry.replacement or 'none listed'} "
                f"(source: {entry.source_url})"
            )
        return 1
    print(f"OK: configured defaults {sorted(configured)} have no shutdown within {args.within_days} days of {today.isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
