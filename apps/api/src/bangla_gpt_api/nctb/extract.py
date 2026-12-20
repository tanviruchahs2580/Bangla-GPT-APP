"""PDF text extraction with per-page provenance and honest quality QC.

Uses pypdf (pure Python). NCTB Bangla PDFs frequently use custom CID
fonts; when text comes out unusable the QC report flags pages as
suspicious instead of silently indexing garbage (master §11/§75).
Image-only scans (the 2025 Class 6 textbooks) have no text layer at all;
with ``ocr_fallback=True`` those pages — and only those — go through the
explicit OCR adapter in :mod:`bangla_gpt_api.nctb.ocr` and are labelled
encoding ``"ocr"``. The fallback is off by default and never faked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from bangla_gpt_api.nctb.bijoy import convert_bijoy_text, is_likely_legacy_bijoy
from bangla_gpt_api.nctb.normalize import bangla_char_ratio, de_pua, looks_like_garbage
from bangla_gpt_api.nctb.reph import reattach_detached_reph, relocate_reph


def _clean_page_text(text: str) -> str:
    """Resolve symbol-font glyphs and reph artifacts on one page (NBT-001/002).

    The single choke point every extraction path passes through, so a page
    produced by the Bijoy lane and a page already in Unicode cannot drift
    apart in the ways the audit measured:

    * :func:`de_pua` — 2,048 private-use glyphs reached the shipped corpus
      because NCTB prints list markers with a symbol font.
    * :func:`reattach_detached_reph` — the text layer sometimes breaks a
      syllable across a space, leaving ``চতুথ র্ পর্যায়ে`` for ``চতুর্থ
      পর্যায়ে``; a word-level pass cannot see it because there is no word to
      repair. Runs first, so the reph is back inside its word before the
      positional pass reasons about where it belongs.
    * :func:`relocate_reph` — the safety net behind the pre-conversion reph
      fix in :mod:`bangla_gpt_api.nctb.bijoy`. It is a no-op on text whose
      rephs are already logical (it only moves a reph that is *not* followed
      by a consonant), so running it here as well costs nothing and catches
      the case where the converter's own rearrangement step mangled one.
    """
    return relocate_reph(reattach_detached_reph(de_pua(text)))


def _drop_standalone_reph(text: str) -> str:
    """Drop lone র্ tokens (OCR layout noise) from OCR output only.

    Tesseract emits isolated র্ glyphs from bullets, table rules and column
    artifacts. A lone র্ is never a legitimate Bangla word, and the corpus
    reph invariant (zero word-final reph) exists to catch exactly this.
    Word-internal reph (ধর্ম, কর্ম) is untouched.
    """
    # Tesseract emits র্‌ (reph + ZWNJ presentation form); consume the joiner.
    return re.sub(r"(^|\s)র্[\u200c\u200d]?(?=\s|$)", r"\1", text)


def _ocr_text_for_page(pdf_path: Path, page_number: int) -> str:
    """OCR one page via the explicit adapter (seam for tests)."""
    from bangla_gpt_api.nctb.ocr import ocr_pdf_page

    return ocr_pdf_page(pdf_path, page_number)


@dataclass
class PageText:
    page_number: int  # 1-based physical page
    text: str
    encoding: str = "unicode"  # unicode | bijoy-converted | ocr | unusable

    @property
    def usable(self) -> bool:
        return bool(self.text.strip()) and not looks_like_garbage(self.text)


@dataclass
class ExtractionResult:
    source_id: str
    pages: list[PageText] = field(default_factory=list)
    error: str | None = None
    #: set when the page loop stopped at a cap — a truncated book must be
    #: distinguishable from a short one downstream (V4 G7).
    truncated_to_pages: int | None = None
    #: pages where the OCR lane was attempted and failed (tool missing/error);
    #: counted so a mis-provisioned build host cannot silently degrade.
    ocr_failures: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


#: Refuse to open an input larger than this (V4 G7): a hostile or simply
#: enormous PDF fails the build loudly here instead of exhausting the
#: machine's memory inside pypdf. Real NCTB books are far below it (the
#: largest tracked artifact is ~22 MB).
MAX_INPUT_BYTES = 64 * 1024 * 1024

#: Default per-book page bound (V4 G7): the pipeline's books are tens of
#: pages; a parse that claims thousands is a broken file, and an unbounded
#: loop on one is a hang, not a build error. Explicit max_pages still wins.
DEFAULT_MAX_PAGES = 2000


def _extract_page(reader, path: Path, index: int, *, ocr_fallback: bool, result) -> tuple[str, str]:
    """Extract and classify one page (split out of extract_pdf's ratchet)."""
    try:
        raw = reader.pages[index].extract_text() or ""
    except Exception:  # a single unreadable page must not kill the book
        raw = ""
    encoding = "unusable"
    if raw.strip():
        if is_likely_legacy_bijoy(raw):
            try:
                raw = convert_bijoy_text(raw)
                encoding = "bijoy-converted"
            except Exception:  # one bad page never kills a book
                encoding = "unusable"
        elif bangla_char_ratio(raw) > 0.2:
            encoding = "unicode"
        raw = _clean_page_text(raw)
    if (
        ocr_fallback
        and encoding == "unusable"
        and not (raw.strip() and not looks_like_garbage(raw))
    ):
        # Image-only (or garbage-layer) page: OCR is the explicit,
        # opt-in lane. Failure leaves the page unusable — the book
        # never dies and no text is invented.
        try:
            ocr_text = _drop_standalone_reph(_clean_page_text(_ocr_text_for_page(path, index + 1)))
        except Exception:  # one failed page never kills a book
            ocr_text = ""
            result.ocr_failures += 1
        if ocr_text.strip() and bangla_char_ratio(ocr_text) > 0.2:
            raw = ocr_text
            encoding = "ocr"
    return raw, encoding


def extract_pdf(
    path: Path,
    *,
    max_pages: int | None = None,
    max_input_bytes: int = MAX_INPUT_BYTES,
    ocr_fallback: bool = False,
) -> ExtractionResult:
    """Extract page texts; legacy Bijoy pages are converted to Unicode.

    A hard failure yields error=... (never raises). Pages whose text is not
    detectably Bijoy and carries no Bangla are kept but flagged 'unusable'
    via the QC layer — nothing corrupt is silently indexed.
    """
    from pypdf import PdfReader  # imported lazily so tests can stub it

    result = ExtractionResult(source_id=path.stem)
    try:
        if path.exists() and path.stat().st_size > max_input_bytes:
            result.error = (
                f"input_size_exceeds_cap: {path.stat().st_size} bytes > "
                f"{max_input_bytes} (MAX_INPUT_BYTES) — refusing to parse"
            )
            return result
        reader = PdfReader(str(path))
        total = len(reader.pages)
        limit = total if max_pages is None else min(total, max_pages)
        default_cap_applied = max_pages is None and total > DEFAULT_MAX_PAGES
        if default_cap_applied:
            limit = DEFAULT_MAX_PAGES
        for index in range(limit):
            raw, encoding = _extract_page(
                reader, path, index, ocr_fallback=ocr_fallback, result=result
            )
            result.pages.append(PageText(page_number=index + 1, text=raw, encoding=encoding))
        if limit < total:
            result.truncated_to_pages = limit
    except Exception as exc:  # corrupt PDF must not crash the pipeline
        result.error = f"{type(exc).__name__}: {exc}"
    return result


def qc_pages(pages: list[PageText]) -> dict:
    """Quality-control metrics over extracted pages (master §46)."""
    total = len(pages)
    empty = sum(1 for p in pages if not p.text.strip())
    garbage = sum(1 for p in pages if p.text.strip() and looks_like_garbage(p.text))
    usable_pages = [p for p in pages if p.usable]
    all_text = "\n".join(p.text for p in usable_pages)
    encodings: dict[str, int] = {}
    for page in pages:
        encodings[page.encoding] = encodings.get(page.encoding, 0) + 1
    return {
        "total_pages": total,
        "empty_pages": empty,
        "garbage_pages": garbage,
        "usable_pages": len(usable_pages),
        "usable_ratio": round(len(usable_pages) / total, 4) if total else 0.0,
        "bangla_char_ratio_on_usable": round(bangla_char_ratio(all_text), 4),
        "total_chars_on_usable": len(all_text),
        "page_encodings": encodings,
    }
