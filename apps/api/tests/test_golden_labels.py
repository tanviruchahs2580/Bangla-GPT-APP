"""Educator labelling instrument for golden-v4 (B5/B6).

Candidates are templated over chapter/section metadata (the golden-v3
construct rule: no chunk body text is lifted into questions) and are shipped
UNLABELED. The validator must refuse partial/fabricated-looking labels:
a verdict without reviewer+date is a structural error, never a pass.
"""

import importlib.util
import json
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gen = _load("gen_label_candidates")
chk = _load("check_golden_labels")

DISTINCTIVE_BODY = "এই বাক্যটি শুধু চাঙ্কের ভেতরে আছে প্রশ্নে নয়"


def _chunk(section, chapter="অধ্যায় ১"):
    return {
        "chunk_id": "x",
        "chapter": chapter,
        "section": section,
        "text": DISTINCTIVE_BODY,
        "original_text": DISTINCTIVE_BODY,
        "page_start": 1,
        "page_end": 1,
        "parent_id": None,
        "source_spans": [],
    }


def _registry():
    return {
        "src-math": {
            "subject_bn": "গণিত",
            "classes": [6],
            "class_attribution": "explicit-textbook",
            "extraction": "ocr-tesseract-ben",
        }
    }


def _write_chunks(tmp_path):
    path = tmp_path / "src-math.chunks.jsonl"
    rows = [_chunk("অনুশীলনী ১.১"), _chunk("অনুশীলনী ১.১"), _chunk("ভগ্নাংশ")]
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    return path


def test_generator_templates_over_metadata_without_lifting_body(tmp_path):
    payload = gen.build_candidates({_write_path(tmp_path): "src-math"}, _registry())
    questions = [i["question"] for i in payload["items"]]
    assert questions
    assert all(DISTINCTIVE_BODY not in q for q in questions)
    assert any("অনুশীলনী ১.১" in q for q in questions)
    answers = [i for i in payload["items"] if i["expect"] == "answer"]
    refuses = [i for i in payload["items"] if i["expect"] == "refuse"]
    assert answers and refuses
    for item in payload["items"]:
        assert item["label_status"] == "unlabeled"
        assert item["expected_grounded"] is None
        assert item["reviewer"] is None
        assert item["reviewed_at"] is None
        assert item["class_level"] == 6


def _write_path(tmp_path):
    return _write_chunks(tmp_path)


def _item(**overrides):
    base = {
        "id": "a1",
        "question": "প্রশ্ন?",
        "class_level": 6,
        "subject": "mathematics",
        "expect": "answer",
        "label_status": "labeled",
        "expected_grounded": True,
        "reviewer": "শিক্ষক-১",
        "reviewed_at": "2026-12-12",
    }
    base.update(overrides)
    return base


def test_validator_passes_complete_labels_strict():
    payload = {"items": [_item()]}
    assert chk.validate(payload, strict=True) == []


def test_validator_rejects_verdict_without_reviewer():
    payload = {"items": [_item(reviewer=None)]}
    errors = chk.validate(payload, strict=False)
    assert any("reviewer" in e for e in errors)


def test_validator_rejects_partial_label_fields():
    payload = {"items": [_item(label_status="unlabeled", expected_grounded=True)]}
    assert chk.validate(payload, strict=False) != []


def test_validator_strict_requires_all_labeled():
    payload = {
        "items": [
            _item(label_status="unlabeled", expected_grounded=None, reviewer=None, reviewed_at=None)
        ]
    }
    assert chk.validate(payload, strict=False) == []
    assert chk.validate(payload, strict=True) != []


def test_validator_rejects_duplicates():
    payload = {"items": [_item(), _item()]}
    assert chk.validate(payload, strict=False) != []


def test_validator_allows_same_question_in_different_subjects():
    payload = {
        "items": [
            _item(),
            _item(id="b2", subject="science"),
        ]
    }
    assert chk.validate(payload, strict=False) == []


def test_main_exit_codes(tmp_path):
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps({"items": [_item()]}, ensure_ascii=False), encoding="utf-8")
    assert chk.main([str(path), "--strict"]) == 0
    path.write_text(
        json.dumps({"items": [_item(reviewer=None)]}, ensure_ascii=False),
        encoding="utf-8",
    )
    assert chk.main([str(path)]) == 1
    assert chk.main([str(tmp_path / "absent.json")]) == 2


def test_validator_rejects_bad_reviewed_at_and_missing_id():
    payload = {"items": [_item(id="", reviewed_at="12 Dec 2026")]}
    errors = chk.validate(payload, strict=False)
    assert any("reviewed_at" in e for e in errors)
    assert any("id" in e for e in errors)


def test_validator_non_dict_payload_is_error_not_crash():
    assert chk.validate(["not-a-dict"], strict=False) != []


def test_generator_uses_basenames_and_records_source_id(tmp_path):
    path = _write_chunks(tmp_path)
    payload = gen.build_candidates({path: "src-math"}, _registry())
    assert payload["generated_from"]["chunk_files"] == [path.name]
    answers = [i for i in payload["items"] if i["expect"] == "answer"]
    assert answers and all(i.get("source_id") == "src-math" for i in answers)


def test_generator_skips_dominant_footer_construct(tmp_path):
    rows = [_chunk("", chapter="শেষে শিক্ষার্থীরা _")] * 20 + [_chunk("ভগ্নাংশ")] * 5
    path = tmp_path / "src-math.chunks.jsonl"
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    payload = gen.build_candidates({path: "src-math"}, _registry())
    questions = " ".join(i["question"] for i in payload["items"])
    assert "শেষে শিক্ষার্থীরা" not in questions
    assert "ভগ্নাংশ" in questions


def test_generator_chapter_fallback_construct_keeps_chapter(tmp_path):
    rows = [_chunk("", chapter="পদার্থ অধ্যায়"), _chunk("বল")]
    path = tmp_path / "src-math.chunks.jsonl"
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    payload = gen.build_candidates({path: "src-math"}, _registry())
    fallback = [i for i in payload["items"] if i["section"] == "পদার্থ অধ্যায়"]
    assert fallback and fallback[0]["chapter"] == "পদার্থ অধ্যায়"


@pytest.mark.parametrize("argv", [["--bogus"]])
def test_validator_usage_error(argv):
    assert chk.main(argv) == 2
