"""WP-70 inventory script guards: schema-derived, deterministic, flags PII."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load():
    path = Path(__file__).resolve().parents[1] / "scripts" / "inventory_personal_data.py"
    spec = importlib.util.spec_from_file_location("inventory_personal_data", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_inventory_flags_guardian_phone_and_consent() -> None:
    module = _load()
    inventory = module.build_inventory()
    assert inventory["table_count"] >= 40
    by_table = {
        t["table"]: {c["column"]: c["category"] for c in t["flagged_columns"]}
        for t in inventory["tables"]
    }
    assert by_table["parents"]["phone_enc"] == "contact"
    assert any(cat == "consent" for cols in by_table.values() for cat in cols.values())
    # Deterministic: a second build is byte-identical.
    assert module.build_inventory() == inventory
