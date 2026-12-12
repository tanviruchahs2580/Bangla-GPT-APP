#!/usr/bin/env python
"""Surface corpus blockers that committed NCTB manifests must not hide.

The served corpus is built from curriculum documents whose provenance is
committed in `data/nctb/manifests/`. This checker re-derives, per source,
four facts a reader must not have to assemble by hand:

* edition / curriculum year actually known (HSC sources are `UNKNOWN`);
* rights text present in the acquisition ledger (`license_notes`);
* class attribution explicit per source (today it is level-range derivation:
  secondary -> 6-10, hsc -> 11-12, which is NOT a class textbook);
* language label consistent with the measured Bangla-char ratio (the English
  source is labelled `bn` at a ratio of 0.0376).

When `data/nctb/manifests/source_registry.json` is present it is the owner
record and wins for edition/classes/language; its differentiated rights
(storage / indexing / display_excerpts) are then checked directly, and
display remains a blocker until a human legally confirms it.

Low `chapter_coverage` is reported as a warning, not a blocker: extraction
quality improves only once real textbook TOCs exist (BLOCKED_SOURCE_OR_RIGHTS).

Usage:
    python scripts/check_source_registry.py           # report; exit 0
    python scripts/check_source_registry.py --strict  # exit 1 if blockers

Exit codes: 0 = no blockers (or report mode), 1 = blockers in --strict mode,
2 = input missing/unreadable. Wire `--strict` into a corpus job only after
the blockers it lists are resolved by their owner actions; until then it is
a visibility tool, not a gate that would be red for known reasons.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = REPO_ROOT / "data" / "nctb" / "manifests" / "corpus_manifest.json"
DEFAULT_LEDGER = REPO_ROOT / "data" / "nctb" / "manifests" / "acquisition_manifest.jsonl"
DEFAULT_REGISTRY = REPO_ROOT / "data" / "nctb" / "manifests" / "source_registry.json"
_PERMITTED_RIGHTS = {"permitted_restricted", "confirmed"}

_PLACEHOLDERS = {"", "unknown", "tbd", "n/a", "none"}
_LOW_BANGLA_RATIO = 0.1
_CHAPTER_COVERAGE_FLOOR = 0.5


def _is_placeholder(value: object) -> bool:
    return str(value or "").strip().lower() in _PLACEHOLDERS


def load_registry(manifest_path: Path, ledger_path: Path) -> tuple[list[dict], dict[str, dict]]:
    """Load corpus sources and the acquisition ledger keyed by source_id."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ledger: dict[str, dict] = {}
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            entry = json.loads(line)
            ledger[entry["source_id"]] = entry
    return list(manifest.get("sources", [])), ledger


def load_source_registry(registry_path: Path) -> dict[str, dict]:
    """Load the differentiated-rights registry keyed by source_id."""
    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    return {entry["source_id"]: entry for entry in payload.get("sources", [])}


def find_blockers(
    sources: list[dict],
    ledger: dict[str, dict],
    registry: dict[str, dict] | None = None,
) -> list[str]:
    """Per-source facts that block calling the corpus textbook-grounded.

    Without ``registry`` the legacy manifest+ledger rules apply. With it, the
    owner registry wins for edition/classes/language and its differentiated
    rights are checked per use.
    """
    blockers: list[str] = []
    if not sources:
        return ["registry: no sources loaded (empty or malformed manifest)"]
    for source in sources:
        sid = source.get("source_id", "?")
        entry = ledger.get(sid)
        reg = registry.get(sid) if registry is not None else None
        merged = dict(source)
        if registry is not None and reg is None:
            blockers.append(f"{sid}: no entry in source registry (rights undifferentiated)")
        if reg is not None:
            for key in ("edition", "curriculum_year", "classes", "language"):
                if key in reg:
                    merged[key] = reg[key]
            rights = reg.get("rights") or {}
            for use in ("storage", "indexing"):
                if rights.get(use) not in _PERMITTED_RIGHTS:
                    blockers.append(f"{sid}: rights {use} not permitted ({rights.get(use)!r})")
            if rights.get("display_excerpts") != "confirmed":
                blockers.append(
                    f"{sid}: display rights not confirmed "
                    f"(display_excerpts={rights.get('display_excerpts')!r})"
                )
        elif entry is None or _is_placeholder(entry.get("license_notes")):
            blockers.append(f"{sid}: rights/license_notes missing in acquisition ledger")
        if _is_placeholder(merged.get("edition")) or _is_placeholder(merged.get("curriculum_year")):
            blockers.append(
                f"{sid}: edition unknown "
                f"(curriculum_year={merged.get('curriculum_year')!r}, "
                f"edition={merged.get('edition')!r})"
            )
        classes = merged.get("classes")
        if not (isinstance(classes, list) and classes):
            blockers.append(
                f"{sid}: no explicit per-class attribution "
                f"(level-range derivation from level={source.get('level')!r})"
            )
        language = merged.get("language") or (entry.get("language") if entry else None)
        ratio = source.get("bangla_char_ratio_on_usable")
        if language == "bn":
            if not isinstance(ratio, (int, float)):
                blockers.append(
                    f"{sid}: language label 'bn' but bangla_char_ratio_on_usable missing"
                )
            elif ratio < _LOW_BANGLA_RATIO:
                blockers.append(
                    f"{sid}: language label 'bn' contradicts measured "
                    f"bangla_char_ratio_on_usable={ratio}"
                )
    return blockers


def find_warnings(sources: list[dict]) -> list[str]:
    """Extraction-quality issues that do not by themselves block release."""
    warnings: list[str] = []
    for source in sources:
        coverage = source.get("chapter_coverage")
        if isinstance(coverage, (int, float)) and coverage < _CHAPTER_COVERAGE_FLOOR:
            warnings.append(
                f"{source.get('source_id', '?')}: chapter_coverage={coverage} "
                f"below {_CHAPTER_COVERAGE_FLOOR} (heading metadata largely absent)"
            )
    return warnings


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    strict = False
    manifest_path, ledger_path = DEFAULT_MANIFEST, DEFAULT_LEDGER
    registry_path: Path | None = DEFAULT_REGISTRY if DEFAULT_REGISTRY.exists() else None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--strict":
            strict = True
        elif arg == "--manifest" and i + 1 < len(args):
            i += 1
            manifest_path = Path(args[i])
        elif arg == "--ledger" and i + 1 < len(args):
            i += 1
            ledger_path = Path(args[i])
        elif arg == "--registry" and i + 1 < len(args):
            i += 1
            registry_path = Path(args[i])
        elif arg == "--no-registry":
            registry_path = None
        else:
            print(f"usage error: unexpected argument {arg!r}", file=sys.stderr)
            return 2
        i += 1

    try:
        sources, ledger = load_registry(manifest_path, ledger_path)
        registry = load_source_registry(registry_path) if registry_path is not None else None
    except (OSError, ValueError, KeyError) as exc:
        print(f"::error::cannot read source registry inputs: {exc}")
        return 2

    blockers = find_blockers(sources, ledger, registry)
    warnings = find_warnings(sources)
    for blocker in blockers:
        print(f"BLOCKER {blocker}")
    for warning in warnings:
        print(f"WARNING {warning}")
    print(
        f"source registry: {len(sources)} sources, "
        f"{len(blockers)} blockers, {len(warnings)} warnings"
    )
    if strict and blockers:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
