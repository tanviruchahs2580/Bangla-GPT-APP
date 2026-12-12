"""check_source_registry: committed NCTB manifests must not silently pass
with unknown editions, missing rights, derived class attribution, or a
language label that contradicts the measured text (enterprise B1/B2/B3).
"""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_source_registry.py"

_spec = importlib.util.spec_from_file_location("check_source_registry", SCRIPT)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)


def _source(**overrides):
    base = {
        "source_id": "nctb-secondary-aaaa",
        "level": "secondary",
        "subject_bn": "বাংলা",
        "curriculum_year": "2012",
        "edition": "প্রকাশকাল ২০১২",
        "classes": [6, 7, 8, 9, 10],
        "bangla_char_ratio_on_usable": 1.0,
        "chapter_coverage": 0.9,
    }
    base.update(overrides)
    return base


def _ledger(source_id="nctb-secondary-aaaa", **overrides):
    base = {
        "source_id": source_id,
        "language": "bn",
        "license_notes": "Official NCTB public download; copyright NCTB.",
    }
    base.update(overrides)
    return {source_id: base}


def test_clean_source_has_no_blockers_or_warnings():
    sources = [_source()]
    assert chk.find_blockers(sources, _ledger()) == []
    assert chk.find_warnings(sources) == []


def test_unknown_edition_is_a_blocker():
    sources = [_source(curriculum_year="UNKNOWN", edition="UNKNOWN")]
    blockers = chk.find_blockers(sources, _ledger())
    assert any("edition" in b for b in blockers)


def test_missing_ledger_entry_is_a_rights_blocker():
    blockers = chk.find_blockers([_source()], {})
    assert any("rights" in b for b in blockers)


def test_missing_license_notes_is_a_rights_blocker():
    blockers = chk.find_blockers([_source()], _ledger(license_notes=""))
    assert any("rights" in b for b in blockers)


def test_level_range_class_attribution_is_a_blocker():
    source = _source()
    del source["classes"]
    blockers = chk.find_blockers([source], _ledger())
    assert any("class" in b for b in blockers)


def test_bn_label_with_low_bangla_ratio_is_a_blocker():
    sources = [_source(bangla_char_ratio_on_usable=0.04)]
    blockers = chk.find_blockers(sources, _ledger())
    assert any("language" in b for b in blockers)


def test_low_chapter_coverage_is_a_warning_not_a_blocker():
    sources = [_source(chapter_coverage=0.0)]
    assert chk.find_blockers(sources, _ledger()) == []
    assert any("chapter" in w for w in chk.find_warnings(sources))


def test_empty_registry_is_a_blocker_not_silent_pass():
    assert chk.find_blockers([], {}) != []


def test_classes_as_range_string_is_a_blocker():
    blockers = chk.find_blockers([_source(classes="6-10")], _ledger())
    assert any("class" in b for b in blockers)


def test_lowercase_unknown_edition_is_a_blocker():
    blockers = chk.find_blockers([_source(edition="unknown")], _ledger())
    assert any("edition" in b for b in blockers)


def test_placeholder_rights_are_a_blocker():
    blockers = chk.find_blockers([_source()], _ledger(license_notes="TBD"))
    assert any("rights" in b for b in blockers)


def test_missing_ratio_with_bn_label_is_a_blocker():
    source = _source()
    del source["bangla_char_ratio_on_usable"]
    blockers = chk.find_blockers([source], _ledger())
    assert any("language" in b for b in blockers)


def _write_fixture(tmp_path, source):
    manifest = tmp_path / "corpus_manifest.json"
    ledger = tmp_path / "acquisition_manifest.jsonl"
    import json

    manifest.write_text(json.dumps({"sources": [source]}), encoding="utf-8")
    entry = _ledger()[source["source_id"]]
    ledger.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    return ["--manifest", str(manifest), "--ledger", str(ledger)]


def test_main_exit_codes_report_strict_and_errors(tmp_path):
    # --no-registry pins the legacy manifest+ledger mode these fixtures target.
    blocked = [*_write_fixture(tmp_path, _source(edition="UNKNOWN", classes=None)), "--no-registry"]
    assert chk.main(blocked) == 0  # report mode never gates
    assert chk.main([*blocked, "--strict"]) == 1
    clean = [*_write_fixture(tmp_path, _source()), "--no-registry"]
    assert chk.main([*clean, "--strict"]) == 0
    assert chk.main(["--manifest", str(tmp_path / "absent.json")]) == 2
    assert chk.main(["--bogus"]) == 2


def _registry_entry(**overrides):
    entry = {
        "source_id": "nctb-secondary-aaaa",
        "edition": "2025 academic year (NCTB textbook portal)",
        "curriculum_year": "2025",
        "language": "bn",
        "classes": [6],
        "rights": {
            "storage": "permitted_restricted",
            "indexing": "permitted_restricted",
            "display_excerpts": "not_confirmed",
        },
    }
    entry.update(overrides)
    return {"nctb-secondary-aaaa": entry}


def test_registry_mode_display_rights_block_until_confirmed():
    source = _source(edition="UNKNOWN", classes=None)
    blockers = chk.find_blockers([source], _ledger(), _registry_entry())
    # Registry supplies edition + explicit class: those legacy blockers clear.
    assert not any("edition" in b for b in blockers)
    assert not any("per-class" in b for b in blockers)
    # Display of excerpts is the remaining rights blocker.
    assert any("display" in b for b in blockers)


def test_registry_mode_all_clear_when_display_confirmed():
    entry = _registry_entry()
    entry["nctb-secondary-aaaa"]["rights"]["display_excerpts"] = "confirmed"
    source = _source(edition="UNKNOWN", classes=None)
    assert chk.find_blockers([source], _ledger(), entry) == []


def test_registry_mode_missing_entry_is_blocker():
    blockers = chk.find_blockers([_source()], _ledger(), {})
    assert any("registry" in b for b in blockers)


def test_registry_mode_language_correction_clears_mislabel():
    source = _source(bangla_char_ratio_on_usable=0.04)
    entry = _registry_entry(language="en")
    blockers = chk.find_blockers([source], _ledger(), entry)
    assert not any("language" in b for b in blockers)


def test_real_manifests_surface_known_blockers():
    """The committed corpus is known-blocked; the checker must say so exactly.

    Registry mode (15 sources: 9 legacy curriculum documents + 6 approved
    Class 6 textbooks). When a blocker class is resolved by its owner action,
    update the exact counts below — that edit is the record that it closed.
    """
    root = Path(__file__).resolve().parents[3]
    sources, ledger = chk.load_registry(
        root / "data" / "nctb" / "manifests" / "corpus_manifest.json",
        root / "data" / "nctb" / "manifests" / "acquisition_manifest.jsonl",
    )
    registry = chk.load_source_registry(
        root / "data" / "nctb" / "manifests" / "source_registry.json"
    )
    assert len(sources) == 15
    assert len(registry) == 15
    blockers = chk.find_blockers(sources, ledger, registry)
    assert sum("edition unknown" in b for b in blockers) == 4  # HSC UNKNOWN
    assert sum("per-class" in b for b in blockers) == 9  # legacy level-range only
    assert sum("language label" in b for b in blockers) == 0  # registry corrected en
    assert sum("display rights not confirmed" in b for b in blockers) == 15
    assert sum("rights storage" in b or "rights indexing" in b for b in blockers) == 0
    assert sum("no entry in source registry" in b for b in blockers) == 0
    assert len(blockers) == 28
