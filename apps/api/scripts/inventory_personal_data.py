"""WP-70 data inventory: every table/column that may hold personal data.

Reads the SQLAlchemy metadata (no database connection) and classifies
columns by name heuristics so the DPIA inventory is generated from the
schema, not hand-maintained. Categories are starting points for counsel's
lawful-basis review, not legal conclusions. Output is deterministic JSON;
`--output PATH` writes it, otherwise stdout. Exit 0 always (inventory is
evidence, not a gate).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("contact", re.compile(r"phone|email|contact|address", re.IGNORECASE)),
    ("network-identifier", re.compile(r"\bip\b|_ip$|user_agent|device", re.IGNORECASE)),
    ("consent", re.compile(r"consent", re.IGNORECASE)),
    ("credential", re.compile(r"password|token|secret|hash", re.IGNORECASE)),
    ("identity", re.compile(r"birth|nid|national|_name$|^name$", re.IGNORECASE)),
    (
        "learning-record",
        re.compile(r"answer|score|mastery|attempt|progress|elo|ability", re.IGNORECASE),
    ),
)


def classify(column_name: str) -> str | None:
    for category, pattern in _PATTERNS:
        if pattern.search(column_name):
            return category
    return None


def build_inventory() -> dict:
    from bangla_gpt_api.db.models import Base

    tables = []
    flagged_total = 0
    for table in Base.metadata.sorted_tables:
        flagged = []
        for column in table.columns:
            category = classify(column.name)
            if category is not None:
                flagged.append({"column": column.name, "category": category})
        if flagged:
            flagged_total += len(flagged)
        tables.append(
            {
                "table": table.name,
                "column_count": len(table.columns),
                "flagged_columns": flagged,
            }
        )
    return {"table_count": len(tables), "flagged_columns": flagged_total, "tables": tables}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="", help="write JSON here (default: stdout)")
    args = parser.parse_args()
    payload = json.dumps(build_inventory(), indent=2, ensure_ascii=False, sort_keys=True)
    if args.output:
        Path(args.output).write_text(payload + "\n", encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
