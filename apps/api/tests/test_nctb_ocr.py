"""OCR fallback for image-only NCTB textbook PDFs (Class 6 2025 route).

The 2025 Class 6 PDFs published by NCTB have no text layer at all (verified:
0 extractable chars in Math/Science). `extract_pdf` must keep its current
behaviour by default, and only OCR a page when explicitly enabled — with the
result honestly labelled encoding="ocr", never faked as a text layer.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from bangla_gpt_api.nctb import ocr as ocr_mod

BANGLA_PAGE = "জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড অনুশীলনী গণিত সংখ্যা"


class _FakePage:
    def __init__(self, text):
        self._text = text

    def extract_text(self):
        return self._text


def _reader(pages):
    class FakeReader:
        pass

    FakeReader.pages = pages
    return FakeReader()


def test_ocr_image_uses_ben_language():
    seen = {}

    def fake_run(argv, input_bytes=None):
        seen["argv"] = argv
        return 0, BANGLA_PAGE.encode("utf-8"), b""

    # Tool discovery is faked too: these tests pin argv construction, and
    # CI runners have no tesseract/poppler installed.
    with (
        patch.object(ocr_mod, "_run_command", fake_run),
        patch.object(ocr_mod, "_find_tool", lambda name: f"/fake/{name}"),
    ):
        text = ocr_mod.ocr_image(b"\x89PNG-fake")
    assert "অনুশীলনী" in text
    assert any("ben" in arg for arg in seen["argv"])


def test_ocr_pdf_page_renders_then_ocrs(tmp_path):
    pdf = tmp_path / "book.pdf"
    pdf.write_bytes(b"%PDF-fake")
    calls = []

    def fake_run(argv, input_bytes=None):
        calls.append(argv)
        if "pdftoppm" in argv[0]:
            prefix = argv[-1]
            Path(prefix + "-11.png").write_bytes(b"\x89PNG-fake")
            return 0, b"", b""
        return 0, BANGLA_PAGE.encode("utf-8"), b""

    with (
        patch.object(ocr_mod, "_run_command", fake_run),
        patch.object(ocr_mod, "_find_tool", lambda name: f"/fake/{name}"),
    ):
        text = ocr_mod.ocr_pdf_page(pdf, 11)
    assert "অনুশীলনী" in text
    render = calls[0]
    assert "-f" in render and "11" in render
    assert "-r" in render  # explicit DPI, not a tool default


def test_ocr_pdf_page_raises_when_tools_fail(tmp_path):
    pdf = tmp_path / "book.pdf"
    pdf.write_bytes(b"%PDF-fake")

    def failing(argv, input_bytes=None):
        return 1, b"", b"boom"

    with (
        patch.object(ocr_mod, "_run_command", failing),
        patch.object(ocr_mod, "_find_tool", lambda name: f"/fake/{name}"),
    ):
        with pytest.raises(ocr_mod.OcrError):
            ocr_mod.ocr_pdf_page(pdf, 1)


def test_extract_default_does_not_ocr_image_only_pages(monkeypatch):
    from bangla_gpt_api.nctb import extract as extract_mod

    def boom(*a, **k):  # pragma: no cover - must never be called
        raise AssertionError("OCR must stay off by default")

    monkeypatch.setattr(extract_mod, "_ocr_text_for_page", boom)
    pdf = Path("dummy.pdf")
    with patch("pypdf.PdfReader", return_value=_reader([_FakePage("")])):
        result = extract_mod.extract_pdf(pdf)
    assert result.pages[0].encoding == "unusable"
    assert not result.pages[0].usable


def test_extract_ocr_fallback_labels_encoding_and_cleans(monkeypatch):
    from bangla_gpt_api.nctb import extract as extract_mod

    monkeypatch.setattr(extract_mod, "_ocr_text_for_page", lambda path, n: BANGLA_PAGE)
    pdf = Path("dummy.pdf")
    with patch(
        "pypdf.PdfReader",
        return_value=_reader([_FakePage(""), _FakePage(BANGLA_PAGE)]),
    ):
        result = extract_mod.extract_pdf(pdf, ocr_fallback=True)
    # OCR ran only for the empty page; the text page kept its unicode lane.
    assert result.pages[0].encoding == "ocr"
    assert result.pages[0].usable
    assert "অনুশীলনী" in result.pages[0].text
    assert result.pages[1].encoding == "unicode"
    report = extract_mod.qc_pages(result.pages)
    assert report["page_encodings"] == {"ocr": 1, "unicode": 1}


def test_extract_ocr_failure_leaves_page_unusable_not_raised(monkeypatch):
    from bangla_gpt_api.nctb import extract as extract_mod

    def boom(*a, **k):
        raise ocr_mod.OcrError("tesseract missing")

    monkeypatch.setattr(extract_mod, "_ocr_text_for_page", boom)
    pdf = Path("dummy.pdf")
    with patch("pypdf.PdfReader", return_value=_reader([_FakePage("")])):
        result = extract_mod.extract_pdf(pdf, ocr_fallback=True)
    assert result.ok
    assert result.pages[0].encoding == "unusable"


def test_ocr_lane_drops_standalone_reph_tokens(monkeypatch):
    """OCR layout noise emits lone র্ tokens; a lone র্ is never a Bangla word.

    The born-digital lane is untouched — this runs only on OCR output.
    """
    from bangla_gpt_api.nctb import extract as extract_mod

    # Tesseract emits the presentation form র্‌ (reph + ZWNJ); both must drop.
    noisy = "অপ্রকৃত ভগ্নাংশ: র্ সাধারণ র্‌ ভগ্নাংশে ধর্ম বজায় থাকে"
    monkeypatch.setattr(extract_mod, "_ocr_text_for_page", lambda path, n: noisy)
    pdf = Path("dummy.pdf")
    with patch("pypdf.PdfReader", return_value=_reader([_FakePage("")])):
        result = extract_mod.extract_pdf(pdf, ocr_fallback=True)
    text = result.pages[0].text
    assert " র্ " not in f" {text} "
    assert "র্‌" not in text
    assert "ধর্ম" in text  # legitimate word-internal reph untouched
    assert result.pages[0].encoding == "ocr"


def test_class6_acquisition_stamps_2025_not_2012(tmp_path):
    """acquire_many must not stamp the 2012 curriculum edition on 2025 books."""
    from bangla_gpt_api.nctb.acquisition import acquire_many
    from bangla_gpt_api.nctb.sources import CLASS6_2025_ARTIFACTS

    def fake_fetch(url):
        return b"%PDF-fake-body-" + url.encode()[-8:], "application/pdf"

    records = acquire_many(
        list(CLASS6_2025_ARTIFACTS[:1]),
        tmp_path / "raw",
        tmp_path / "manifests" / "acquisition_manifest.jsonl",
        delay_seconds=0,
        fetcher=fake_fetch,
    )
    assert records[0].source_status == "acquired"
    assert records[0].curriculum_year == "2025"
    assert records[0].edition != "প্রকাশকাল ২০১২"


def test_acquire_accepts_octet_stream_pdf_by_magic(tmp_path):
    """Google Drive serves PDFs as application/octet-stream; magic decides."""
    from bangla_gpt_api.nctb.acquisition import acquire_artifact
    from bangla_gpt_api.nctb.sources import CLASS6_2025_ARTIFACTS

    def fake_fetch(url):
        return b"%PDF-1.6 fake-body", "application/octet-stream"

    record = acquire_artifact(
        CLASS6_2025_ARTIFACTS[0],
        tmp_path / "raw",
        tmp_path / "acquisition_manifest.jsonl",
        delay_seconds=0,
        fetcher=fake_fetch,
    )
    assert record.source_status == "acquired"
    assert (tmp_path / "raw" / record.file_name).exists()


def test_acquire_still_rejects_non_pdf_octet_stream(tmp_path):
    from bangla_gpt_api.nctb.acquisition import acquire_artifact
    from bangla_gpt_api.nctb.sources import CLASS6_2025_ARTIFACTS

    def fake_fetch(url):
        return b"<html>not a pdf</html>", "application/octet-stream"

    record = acquire_artifact(
        CLASS6_2025_ARTIFACTS[0],
        tmp_path / "raw",
        tmp_path / "acquisition_manifest.jsonl",
        delay_seconds=0,
        fetcher=fake_fetch,
    )
    assert record.source_status == "failed"


def test_append_record_writes_lf_only(tmp_path):
    """Ledger bytes are hashed into the corpus manifest; CRLF appends on
    Windows made the committed blob's SHA diverge from the manifest."""
    from bangla_gpt_api.nctb.manifest import append_record, make_record

    record = make_record(
        artifact_source_id="nctb-secondary-test",
        url="https://example.invalid/x.pdf",
        parent_url="https://example.invalid/",
        content_hash="0" * 64,
        file_name="x.pdf",
        file_type="application/pdf",
        file_size=3,
        level="secondary",
        subject_bn="গণিত",
        curriculum_year="2025",
        status="acquired",
        edition="2025 academic year (NCTB textbook portal)",
    )
    target = tmp_path / "acquisition_manifest.jsonl"
    append_record(target, record)
    append_record(target, record)
    assert b"\r" not in target.read_bytes()


def test_extract_counts_ocr_failures(monkeypatch):
    from bangla_gpt_api.nctb import extract as extract_mod

    def boom(*a, **k):
        raise ocr_mod.OcrError("tesseract missing")

    monkeypatch.setattr(extract_mod, "_ocr_text_for_page", boom)
    pdf = Path("dummy.pdf")
    with patch("pypdf.PdfReader", return_value=_reader([_FakePage(""), _FakePage("")])):
        result = extract_mod.extract_pdf(pdf, ocr_fallback=True)
    assert result.ocr_failures == 2


def test_build_corpus_ocr_preflight_fails_loudly(tmp_path, monkeypatch):
    """--ocr without tools must refuse up front, not degrade per page."""
    import importlib.util
    import sys

    script = Path(__file__).resolve().parents[1] / "scripts" / "build_nctb_corpus.py"
    spec = importlib.util.spec_from_file_location("build_nctb_corpus", script)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_nctb_corpus"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(ocr_mod, "ocr_available", lambda: False)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build",
            "--data-dir",
            str(tmp_path),
            "--subset",
            "class6-2025",
            "--ocr",
            "--skip-acquire",
        ],
    )
    assert mod.main() == 2


def test_edition_block_covers_textbook_portal_sources():
    from bangla_gpt_api.nctb.corpus import _edition_block
    from bangla_gpt_api.nctb.manifest import make_record
    from bangla_gpt_api.nctb.sources import CLASS6_2025_ARTIFACTS

    portal = make_record(
        artifact_source_id="x",
        url="https://example.invalid/x.pdf",
        parent_url=CLASS6_2025_ARTIFACTS[0].parent_page,
        content_hash="0" * 64,
        file_name="x.pdf",
        file_type="application/pdf",
        file_size=1,
        level="secondary",
        subject_bn="গণিত",
        curriculum_year="2025",
        status="acquired",
        edition="2025 academic year (NCTB textbook portal)",
    )
    block = _edition_block([portal])
    assert block["textbook_portal_2025"]["curriculum_year"] == "2025"
    assert block["secondary"]  # legacy keys preserved
    legacy = _edition_block([])
    assert "textbook_portal_2025" not in legacy


def test_process_source_missing_raw_file_reports_and_appends(tmp_path):
    """process_source's missing-raw path: honest error summary, report
    written on first use and appended (not clobbered) on the second."""
    import json

    from bangla_gpt_api.nctb.corpus import process_source
    from bangla_gpt_api.nctb.manifest import SourceRecord

    def record(source_id: str) -> SourceRecord:
        return SourceRecord(
            source_id=source_id,
            source_url="https://example.invalid/book.pdf",
            parent_url="https://example.invalid/",
            retrieved_at="2026-12-20T00:00:00+00:00",
            content_hash="0" * 64,
            file_name=f"{source_id}.pdf",
            file_type="pdf",
            file_size=1,
            level="secondary",
            subject_bn="গণিত",
            book="গণিত",
            curriculum_year="2025",
            edition="2025 academic year (NCTB textbook portal)",
        )

    report_path = tmp_path / "reports" / "quality.json"
    raw_dir = tmp_path / "raw"
    first = process_source(
        record("missing-one"), raw_dir, tmp_path / "ex", tmp_path / "no", report_path
    )
    assert first["error"] == "raw file missing"
    second = process_source(
        record("missing-two"), raw_dir, tmp_path / "ex", tmp_path / "no", report_path
    )
    assert second["error"] == "raw file missing"
    reports = json.loads(report_path.read_text(encoding="utf-8"))
    assert set(reports) == {"missing-one", "missing-two"}
    assert reports["missing-one"]["error"] == "raw file missing"


def test_class6_2025_artifacts_registered():
    from bangla_gpt_api.nctb import CLASS6_2025_ARTIFACTS
    from bangla_gpt_api.nctb.sources import find_artifact

    assert len(CLASS6_2025_ARTIFACTS) == 6
    ids = [a.source_id for a in CLASS6_2025_ARTIFACTS]
    assert len(set(ids)) == 6
    for artifact in CLASS6_2025_ARTIFACTS:
        assert artifact.level == "secondary"
        assert "drive.google.com" in artifact.url
        assert find_artifact(artifact.file_id[:8]) is artifact
