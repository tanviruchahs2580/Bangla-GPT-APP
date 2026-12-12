#!/usr/bin/env python
"""Validate educator labels on golden-v4 candidates.

Structural errors exit 1 in every mode: duplicate items, a verdict without
reviewer/date, partial label fields, unknown expect values. Incompleteness
(unlabeled items remaining) exits 1 only under ``--strict`` — report mode
prints the labelled/unlabelled counts so a labelling round can be tracked.
A label is only a label when an identifiable reviewer asserted
``expected_grounded`` on a date; anything less is not evidence.

Usage:
    python scripts/check_golden_labels.py [candidates.json] [--strict]
Exit codes: 0 = valid (/ complete under --strict), 1 = errors, 2 = usage/input.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CANDIDATES = REPO_ROOT / "apps" / "api" / "eval" / "golden_v4_candidates.json"

_LABEL_FIELDS = ("expected_grounded", "reviewer", "reviewed_at")


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate(payload: dict, *, strict: bool = False) -> list[str]:
    """Return structural/incompleteness errors for a candidates payload."""
    if not isinstance(payload, dict):
        return ["candidates payload must be a JSON object"]
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        return ["candidates payload has no items"]
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_questions: set[tuple] = set()
    unlabeled = 0
    for item in items:
        if not isinstance(item, dict):
            errors.append("item: must be a JSON object")
            continue
        label = f"item {item.get('id', '?')}"
        if not str(item.get("id") or "").strip():
            errors.append(f"{label}: id is required")
        if item.get("id") in seen_ids:
            errors.append(f"{label}: duplicate id")
        seen_ids.add(item.get("id"))
        # The same templated question in two subjects is two items (the
        # expected corpus differs); only (question, subject, class) repeats
        # are duplicates.
        qkey = (item.get("question"), item.get("subject"), item.get("class_level"))
        if qkey in seen_questions:
            errors.append(f"{label}: duplicate question")
        seen_questions.add(qkey)
        if item.get("expect") not in ("answer", "refuse"):
            errors.append(f"{label}: expect must be 'answer' or 'refuse'")
        status = item.get("label_status")
        present = [f for f in _LABEL_FIELDS if item.get(f) is not None]
        if status == "labeled":
            missing = [f for f in _LABEL_FIELDS if item.get(f) is None]
            if missing:
                errors.append(
                    f"{label}: labeled but missing {', '.join(missing)} "
                    "(a verdict needs expected_grounded + reviewer + reviewed_at)"
                )
            if not isinstance(item.get("expected_grounded"), bool):
                errors.append(f"{label}: expected_grounded must be a boolean")
            if not str(item.get("reviewer") or "").strip():
                errors.append(f"{label}: reviewer must be a non-empty identifier")
            if not _DATE_RE.match(str(item.get("reviewed_at") or "")):
                errors.append(f"{label}: reviewed_at must be YYYY-MM-DD")
        elif status == "unlabeled":
            unlabeled += 1
            if present:
                errors.append(
                    f"{label}: unlabeled but label fields set ({', '.join(present)}); "
                    "partial labels are not evidence"
                )
        else:
            errors.append(f"{label}: label_status must be 'labeled' or 'unlabeled'")
    if strict and unlabeled:
        errors.append(f"{unlabeled} item(s) still unlabeled (--strict requires complete labels)")
    return errors


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    path = DEFAULT_CANDIDATES
    strict = False
    for arg in args:
        if arg == "--strict":
            strict = True
        elif not arg.startswith("-"):
            path = Path(arg)
        else:
            print(f"usage error: unexpected argument {arg!r}", file=sys.stderr)
            return 2
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"::error::cannot read {path}: {exc}")
        return 2
    errors = validate(payload, strict=strict)
    items = payload.get("items", []) if isinstance(payload, dict) else []
    labeled = sum(1 for i in items if i.get("label_status") == "labeled")
    for error in errors:
        print(f"::error::{error}")
    print(f"golden labels: {labeled}/{len(items)} labeled")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
