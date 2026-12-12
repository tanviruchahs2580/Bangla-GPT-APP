"""Tests for the NCTB acquisition/processing pipeline (no network access)."""

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import ClassVar

from bangla_gpt_api.curriculum.models import Chunk
from bangla_gpt_api.data.nctb_loader import LEVEL_CLASS_RANGE, load_nctb_corpus
from bangla_gpt_api.nctb.acquisition import acquire_artifact
from bangla_gpt_api.nctb.chunking import chunk_pages
from bangla_gpt_api.nctb.extract import PageText, qc_pages
from bangla_gpt_api.nctb.manifest import load_manifest
from bangla_gpt_api.nctb.normalize import (
    bangla_char_ratio,
    detect_class_level,
    looks_like_garbage,
    normalize_bangla,
)
from bangla_gpt_api.nctb.sources import NctbArtifact, find_artifact

BANGLA_CELL = "কোষ হলো জীবদেহের ক্ষুদ্রতম গঠনগত ও কার্যগত একক।"


def _fake_fetcher(body: bytes = b"%PDF-1.4 fake", content_type: str = "application/pdf"):
    calls = []

    def fetch(url: str, **_):
        calls.append(url)
        return body, content_type

    fetch.calls = calls  # type: ignore[attr-defined]
    return fetch


ARTIFACT = NctbArtifact(
    file_id="abcdef1234567890abcdef1234567890",
    subject_bn="পদার্থবিদ্যা",
    level="hsc",
    parent_page="https://nctb.gov.bd/pages/files/x",
    storage_url=("https://objectstorage.example.com/abcdef1234567890abcdef1234567890.pdf"),
)


class TestNormalize:
    def test_nfc_and_zero_width_removal(self) -> None:
        out = normalize_bangla("কো\u200dষ কী?\u200b")
        assert "\u200b" not in out and "\u200d" not in out

    def test_whitespace_collapses(self) -> None:
        assert normalize_bangla("  a   b \n c ") == "a b c"

    def test_ascii_digits_option(self) -> None:
        assert normalize_bangla("শ্রেণি ৬", ascii_digits=True) == "শ্রেণি 6"

    def test_bangla_ratio(self) -> None:
        assert bangla_char_ratio("কোষ বিজ্ঞান") == 1.0
        mixed = bangla_char_ratio("photosynthesis সালোকসংশ্লেষণ")
        assert 0 < mixed < 1

    def test_garbage_detection(self) -> None:
        assert looks_like_garbage("")
        assert looks_like_garbage("abc\ufffd\ufffd\ufffd\ufffd")
        assert not looks_like_garbage("কোষ জীবনের একক")

    def test_detect_class_level_single(self) -> None:
        text = "জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড\nষষ্ঠ শ্রেণি\nবিজ্ঞান"
        assert detect_class_level(text) == 6

    def test_detect_class_level_multi_is_none(self) -> None:
        assert detect_class_level("ষষ্ঠ শ্রেণি ও সপ্তম শ্রেণি") is None

    def test_detect_class_level_absent(self) -> None:
        assert detect_class_level("কোনো শ্রেণির উল্লেখ নেই") is None


class TestAcquisition:
    def test_acquire_then_resume_skips_download(self, tmp_path: Path) -> None:
        raw_dir = tmp_path / "raw"
        manifest_path = tmp_path / "manifests" / "m.jsonl"
        fetcher = _fake_fetcher()

        first = acquire_artifact(ARTIFACT, raw_dir, manifest_path, delay_seconds=0, fetcher=fetcher)
        assert first.source_status == "acquired"
        assert (raw_dir / f"{ARTIFACT.source_id}.pdf").exists()
        assert len(fetcher.calls) == 1

        second = acquire_artifact(
            ARTIFACT, raw_dir, manifest_path, delay_seconds=0, fetcher=fetcher
        )
        assert second.source_status == "acquired"
        assert len(fetcher.calls) == 1  # resumed: no re-download

    def test_content_type_validation(self, tmp_path: Path) -> None:
        # The %PDF- magic signature is decisive, not the header: Drive serves
        # real PDFs as application/octet-stream, and a mislabelled text/html
        # header over PDF bytes is still a PDF. Non-PDF bodies are rejected
        # regardless of header (test_nctb_ocr octet-stream cases).
        record = acquire_artifact(
            ARTIFACT,
            tmp_path / "raw",
            tmp_path / "m.jsonl",
            delay_seconds=0,
            fetcher=_fake_fetcher(content_type="text/html"),
        )
        assert record.source_status == "acquired"

    def test_duplicate_hash_detected(self, tmp_path: Path) -> None:
        other = replace(ARTIFACT, file_id="ffffffffffffffffffffffffffffffff", subject_bn="রসায়ন")
        r1 = acquire_artifact(
            ARTIFACT,
            tmp_path / "raw",
            tmp_path / "m.jsonl",
            delay_seconds=0,
            fetcher=_fake_fetcher(),
        )
        r2 = acquire_artifact(
            other,
            tmp_path / "raw",
            tmp_path / "m.jsonl",
            delay_seconds=0,
            fetcher=_fake_fetcher(),
        )
        assert r1.source_status == "acquired"
        assert r2.source_status == "skipped-duplicate"

    def test_manifest_roundtrip(self, tmp_path: Path) -> None:
        manifest_path = tmp_path / "m.jsonl"
        acquire_artifact(
            ARTIFACT,
            tmp_path / "raw",
            manifest_path,
            delay_seconds=0,
            fetcher=_fake_fetcher(),
        )
        records = load_manifest(manifest_path)
        record = records[ARTIFACT.source_id]
        assert record.content_hash
        assert "T" in record.retrieved_at


class TestExtractionQc:
    def test_qc_counts(self) -> None:
        pages = [
            PageText(1, "কোষ জীবের গঠন ও কার্য নিয়ে আলোচনা করে।"),
            PageText(2, "   "),
            PageText(3, "xxxx \ufffd\ufffd\ufffd"),
        ]
        report = qc_pages(pages)
        assert report["total_pages"] == 3
        assert report["empty_pages"] == 1
        assert report["garbage_pages"] == 1
        assert report["usable_pages"] == 1
        assert report["bangla_char_ratio_on_usable"] == 1.0


class TestChunking:
    def _pages(self) -> list[PageText]:
        chapter1 = [
            "অধ্যায়: কোষ",
            f"{BANGLA_CELL} " * 8,
            "অনুশীলনী",
            ("১। কোষ কী? বিস্তারিত বর্ণনা কর এবং চিত্রসহ ব্যাখ্যা কর। " * 6),
        ]
        chapter2 = [
            "অধ্যায়: কোষ বিভাজন",
            "মাইটোসিস কোষ বিভাজনের ফলে সন্ততি কোষের সংখ্যা দ্বিগুণ হয়। " * 8,
        ]
        return [PageText(1, "\n".join(chapter1)), PageText(2, "\n".join(chapter2))]

    def test_chunks_have_chapter_provenance(self) -> None:
        chunks = chunk_pages(self._pages(), source_id="s1")
        assert chunks, "expected chunks"
        chapters = {c.chapter for c in chunks}
        assert "কোষ" in chapters
        assert "কোষ বিভাজন" in chapters

    def test_parent_ids_link_to_chapter_units(self) -> None:
        chunks = chunk_pages(self._pages(), source_id="s1")
        parents = {c.parent_id for c in chunks if c.parent_id}
        assert parents, "chapter parents must exist"

    def test_page_numbers_recorded(self) -> None:
        for chunk in chunk_pages(self._pages(), source_id="s1"):
            assert chunk.page_start >= 1 and chunk.page_end >= chunk.page_start

    def test_section_markers_carry_metadata_not_just_flush(self) -> None:
        # The retrieval units after a section marker must carry the marker
        # line as METADATA, not only use it as a flush boundary:
        # indexable_text double-weights section headings and the vector lane
        # prefixes them — both silently no-op on a corpus with empty sections.
        chunks = chunk_pages(self._pages(), source_id="s1")
        chapter_one = [c for c in chunks if c.chapter == "কোষ"]
        pre_marker = [c for c in chapter_one if c.section == ""]
        post_marker = [c for c in chapter_one if c.section == "অনুশীলনী"]
        assert pre_marker and post_marker, "section metadata must split the chapter units"
        assert all("অনুশীলনী" in c.text for c in post_marker), "marker text stays in the body"

    def test_chapter_heading_resets_section_scope(self) -> None:
        chunks = chunk_pages(self._pages(), source_id="s1")
        chapter_two = [c for c in chunks if c.chapter == "কোষ বিভাজন"]
        assert chapter_two
        assert all(c.section == "" for c in chapter_two)

    def test_unusable_pages_skipped(self) -> None:
        pages = [PageText(1, ""), PageText(2, "\ufffd garbage")]
        assert chunk_pages(pages, source_id="s2") == []


class TestCorpusLoader:
    def _write_pipeline_outputs(self, tmp_path: Path) -> tuple[Path, Path]:
        extracted = tmp_path / "extracted"
        normalized = tmp_path / "normalized"
        extracted.mkdir(parents=True)
        normalized.mkdir(parents=True)

        page_texts = [
            "ষষ্ঠ শ্রেণি বিজ্ঞান",
            "অধ্যায়: কোষ",
            f"{BANGLA_CELL} " * 30,
        ]
        pages_payload = {
            "source_id": "src1",
            "pages": [{"page_number": i + 1, "text": t} for i, t in enumerate(page_texts)],
        }
        (extracted / "src1.pages.json").write_text(
            json.dumps(pages_payload, ensure_ascii=False), encoding="utf-8"
        )
        chunks = chunk_pages([PageText(**p) for p in pages_payload["pages"]], source_id="src1")
        with (normalized / "src1.chunks.jsonl").open("w", encoding="utf-8") as fh:
            for chunk in chunks:
                fh.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")

        report = tmp_path / "quality_report.json"
        report.write_text(
            json.dumps(
                {
                    "src1": {
                        "level": "secondary",
                        "subject_bn": "বিজ্ঞান শাখার বিষয়সমূহ",
                        "curriculum_year": "2012",
                        "bangla_char_ratio_on_usable": 1.0,
                    }
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return normalized, report

    def test_loader_maps_detection_to_single_class(self, tmp_path: Path) -> None:
        assert LEVEL_CLASS_RANGE["secondary"] == (6, 10)
        assert LEVEL_CLASS_RANGE["hsc"] == (11, 12)
        normalized, report = self._write_pipeline_outputs(tmp_path)

        # stamp detection the way attach_detected_classes does
        from bangla_gpt_api.data.nctb_loader import attach_detected_classes

        detections = attach_detected_classes(normalized.parent / "extracted", normalized)
        assert detections["src1"] == 6

        chunks = load_nctb_corpus(normalized, report)
        assert chunks
        assert all(isinstance(c, Chunk) for c in chunks)
        assert {c.meta.class_level for c in chunks} == {6}
        assert all(c.meta.content_type == "nctb" for c in chunks)
        assert all(c.meta.curriculum_year == 2012 for c in chunks)

    def test_unknown_level_sources_never_loaded(self, tmp_path: Path) -> None:
        normalized, report = self._write_pipeline_outputs(tmp_path)
        payload = json.loads(report.read_text(encoding="utf-8"))
        payload["src1"]["level"] = "unknown"
        report.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        assert load_nctb_corpus(normalized, report) == []

    def test_low_bangla_ratio_source_is_logged_loudly(self, tmp_path: Path, caplog) -> None:
        """V4 G5 (S4): a non-Bangla source (English book, failed Bijoy
        conversion) is gated out at nctb_loader — it must never vanish
        silently, because the served corpus's scope would shrink without a
        trace. Every other exclusion path already warns; this one must too."""
        import logging

        normalized, report = self._write_pipeline_outputs(tmp_path)
        payload = json.loads(report.read_text(encoding="utf-8"))
        payload["src1"]["bangla_char_ratio_on_usable"] = 0.05
        report.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        with caplog.at_level(logging.WARNING, logger="bangla_gpt_api.data.nctb_loader"):
            assert load_nctb_corpus(normalized, report) == []
        joined = " ".join(r.getMessage() for r in caplog.records)
        assert "src1" in joined
        assert "bangla" in joined.lower()

    def test_undetected_class_falls_back_to_level_range(self, tmp_path: Path) -> None:
        normalized, report = self._write_pipeline_outputs(tmp_path)
        # remove front-matter page so nothing is detected
        pages_payload = {"source_id": "src1", "pages": []}
        (normalized.parent / "extracted" / "src1.pages.json").write_text(
            json.dumps(pages_payload, ensure_ascii=False), encoding="utf-8"
        )
        chunks = load_nctb_corpus(normalized, report)
        classes = {c.meta.class_level for c in chunks}
        assert classes == set(range(6, 11))


class TestBijoyConversion:
    REAL_BIJOY_HEADER = "RvZxq wkÿvµg 2012"
    REAL_BIJOY_SENTENCE = "evsjv‡`k‡K GKwU ga¨g Av‡qi †`‡k cwiYZ Kivi cÖavb Dcvq"

    def test_signature_detection(self) -> None:
        from bangla_gpt_api.nctb.bijoy import is_likely_legacy_bijoy

        assert is_likely_legacy_bijoy(self.REAL_BIJOY_HEADER)
        assert not is_likely_legacy_bijoy("জাতীয় শিক্ষাক্রম ২০১২")
        assert not is_likely_legacy_bijoy("")

    def test_conversion_to_unicode(self) -> None:
        from bangla_gpt_api.nctb.bijoy import conversion_quality, convert_bijoy_text

        converted = convert_bijoy_text(self.REAL_BIJOY_SENTENCE)
        assert "বাংলাদেশকে" in converted
        assert "প্রধান উপায়" in converted
        header = convert_bijoy_text(self.REAL_BIJOY_HEADER)
        assert "জাতীয়" in header and "২০১২" in header
        # the ÿ→ক্ষ post-fix must have been applied
        assert "ÿ" not in convert_bijoy_text("wkÿvµg")
        quality = conversion_quality(self.REAL_BIJOY_HEADER, header)
        assert quality["improved"] is True

    def test_extract_flags_and_converts_bijoy_pages(self) -> None:
        from unittest.mock import patch

        from bangla_gpt_api.nctb.extract import extract_pdf

        class FakePage:
            def __init__(self, text):
                self._text = text

            def extract_text(self):
                return self._text

        class FakeReader:
            pages: ClassVar[list] = [
                FakePage(self.REAL_BIJOY_HEADER),
                FakePage("জাতীয় শিক্ষাক্রম সরাসরি ইউনিকোড"),
                FakePage(""),
            ]

        pdf = Path("dummy.pdf")  # never opened by FakeReader
        with patch("pypdf.PdfReader", return_value=FakeReader()):
            result = extract_pdf(pdf)
        assert result.ok
        assert result.pages[0].encoding == "bijoy-converted"
        assert "জাতীয়" in result.pages[0].text
        assert result.pages[1].encoding == "unicode"
        report = qc_pages(result.pages)
        assert report["page_encodings"] == {
            "bijoy-converted": 1,
            "unicode": 1,
            "unusable": 1,
        }


class TestExtractionCaps:
    """Resource caps on the untrusted-PDF parse path (V4 G7).

    A hostile or simply enormous file must fail FAST and LOUD inside the
    build: a size cap refuses the open before pypdf allocates, a page cap
    bounds the per-book loop, and both record WHY instead of producing a
    silently truncated book that later passes the QC gate.
    """

    def _reader_stub(self, page_count: int) -> "type":
        from unittest.mock import patch

        class FakePage:
            def extract_text(self):
                return "জাতীয় শিক্ষাক্রম সরাসরি ইউনিকোড"

        class FakeReader:
            pages: ClassVar[list] = [FakePage() for _ in range(page_count)]

        return patch("pypdf.PdfReader", return_value=FakeReader())

    def test_page_cap_limits_pages_and_is_recorded(self, tmp_path: Path) -> None:
        from bangla_gpt_api.nctb.extract import extract_pdf

        pdf = tmp_path / "book.pdf"
        pdf.write_bytes(b"%PDF-1.4 stub")
        with self._reader_stub(page_count=50):
            result = extract_pdf(pdf, max_pages=10)
        assert result.ok
        assert len(result.pages) == 10
        # The truncation is visible in the result, not silent.
        assert result.truncated_to_pages == 10

    def test_default_page_cap_applies_when_none(self, tmp_path: Path) -> None:
        from bangla_gpt_api.nctb.extract import DEFAULT_MAX_PAGES, extract_pdf

        assert DEFAULT_MAX_PAGES == 2000
        pdf = tmp_path / "book.pdf"
        pdf.write_bytes(b"%PDF-1.4 stub")
        with self._reader_stub(page_count=DEFAULT_MAX_PAGES + 5):
            result = extract_pdf(pdf)
        assert len(result.pages) == DEFAULT_MAX_PAGES
        assert result.truncated_to_pages == DEFAULT_MAX_PAGES

    def test_size_cap_refuses_before_parsing(self, tmp_path: Path) -> None:
        from bangla_gpt_api.nctb.extract import extract_pdf

        pdf = tmp_path / "huge.pdf"
        pdf.write_bytes(b"%PDF-1.4 " + b"\x00" * 64)
        result = extract_pdf(pdf, max_input_bytes=10)
        assert not result.ok
        assert "size" in (result.error or "").lower()
        # The reader was never constructed: nothing was parsed.

    def test_default_size_cap_value(self) -> None:
        from bangla_gpt_api.nctb.extract import MAX_INPUT_BYTES

        assert MAX_INPUT_BYTES == 64 * 1024 * 1024


class TestSourcesInventory:
    def test_inventory_shape(self) -> None:
        from bangla_gpt_api.nctb import ALL_ARTIFACTS, HSC_ARTIFACTS, SECONDARY_ARTIFACTS

        assert len(SECONDARY_ARTIFACTS) == 16
        assert len(HSC_ARTIFACTS) == 32
        assert len(ALL_ARTIFACTS) == 48
        ids = {a.source_id for a in ALL_ARTIFACTS}
        assert len(ids) == 48
        assert all(a.url.startswith("https://objectstorage.") for a in ALL_ARTIFACTS)

    def test_find_artifact(self) -> None:
        found = find_artifact("3ce5065b")
        assert found is not None and found.subject_bn == "বাংলা"
        assert find_artifact("nonexistent-zz") is None


class TestChunkIdStability:
    def test_same_prefix_different_text_gets_distinct_ids(self) -> None:
        """A20: ids hash the FULL text, so a shared boilerplate prefix on the
        same page no longer collides two different chunks."""
        filler = "অতিসংক্ষিপ্ত বর্ণনা যা পুনরাবৃত্ত হয়। "
        prefix = filler * 4  # well past the old 80-char hash window
        pages_a = [PageText(1, "অধ্যায়: কোষ\n" + prefix + "প্রথম অনন্য পাঠ্যাংশ। " * 15)]
        pages_b = [PageText(1, "অধ্যায়: কোষ\n" + prefix + "দ্বিতীয় ভিন্ন পাঠ্যাংশ। " * 15)]
        a = chunk_pages(pages_a, source_id="s1")
        b = chunk_pages(pages_b, source_id="s1")
        assert a and b, "both corpora must yield a chunk"
        assert a[0].text[: len(prefix)] == b[0].text[: len(prefix)]
        assert a[0].chunk_id != b[0].chunk_id
