"""Fail when a dependency waiver row has expired.

Parses the `Current waivers` table in docs/dependency_waivers.md and
compares each Expires date with `--today` (default: today). Exit 1 lists
every expired row. A waiver that quietly outlives its date is the failure
this check exists to catch.
"""

from __future__ import annotations

import argparse
import re
from datetime import UTC, date, datetime
from pathlib import Path

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def expired_rows(text: str, today: date) -> list[str]:
    expired: list[str] = []
    for line in text.splitlines():
        if not line.strip().startswith("| GHSA-"):
            continue
        cells = [c.strip() for c in line.split("|")]
        # ['', advisory, package, severity, exposure, control, raised, expires, '']
        if len(cells) < 8 or not _DATE.match(cells[7]):
            expired.append(f"unparseable expiry in row: {cells[1][:60]}")
            continue
        expires = date.fromisoformat(cells[7])
        if expires < today:
            expired.append(f"{cells[1]} expired {cells[7]} (today {today.isoformat()})")
    return expired


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--today", default="", help="reference date YYYY-MM-DD (default: today)")
    parser.add_argument(
        "--register",
        default=str(Path(__file__).resolve().parents[3] / "docs" / "dependency_waivers.md"),
    )
    args = parser.parse_args()
    today = date.fromisoformat(args.today) if args.today else datetime.now(UTC).date()
    text = Path(args.register).read_text(encoding="utf-8")
    expired = expired_rows(text, today)
    if expired:
        for row in expired:
            print(f"FAIL: {row}")
        return 1
    print(f"OK: no expired waivers as of {today.isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
