"""OCR adapter for image-only NCTB textbook PDFs.

The 2025 Class 6 textbooks NCTB publishes are page scans with no text layer
(verified: zero extractable characters in গণিত and বিজ্ঞান). pypdf therefore
yields nothing, and those books were previously quarantined as
``BLOCKED_SOURCE_OR_RIGHTS``. This adapter is the explicit, separate OCR lane
the extraction module always anticipated: render one page with ``pdftoppm``
(poppler) and OCR it with Tesseract (``ben``; ``eng`` added when its data is
present). It is never invoked implicitly — ``extract_pdf`` only calls it when
``ocr_fallback=True`` and a page produced no usable text, and the outcome is
recorded with encoding ``"ocr"`` so OCR provenance is never disguised as a
born-digital text layer. Tool absence is an honest ``OcrError``, not silence.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

#: Per-command ceiling: one rendered page OCRs in seconds; anything near this
#: bound is a hung tool, not a slow page.
_COMMAND_TIMEOUT_SECONDS = 600


class OcrError(RuntimeError):
    """OCR tooling unavailable or failed; callers must not fake text."""


def _run_command(argv: list[str], input_bytes: bytes | None = None) -> tuple[int, bytes, bytes]:
    """Run one external tool; returns (returncode, stdout, stderr)."""
    # argv is built internally from probed tool paths and integer page/DPI
    # arguments; no shell, no user-controlled command string.
    proc = subprocess.run(  # noqa: S603 - argv built internally from probed tool paths and integer page/DPI args; no shell, no user input
        argv,
        input=input_bytes,
        capture_output=True,
        timeout=_COMMAND_TIMEOUT_SECONDS,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _find_tool(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    if name == "tesseract" and os.name == "nt":
        # The standard Windows installer location is not always on PATH for
        # already-running shells; probe it before declaring OCR unavailable.
        candidate = (
            Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
            / "Tesseract-OCR"
            / "tesseract.exe"
        )
        if candidate.exists():
            return str(candidate)
    return None


def _tessdata_dir(tesseract: str) -> Path | None:
    """Directory holding ``ben.traineddata`` (env override wins)."""
    override = os.environ.get("OCR_TESSDATA_DIR")
    if override:
        candidate = Path(override)
        return candidate if (candidate / "ben.traineddata").exists() else None
    default = Path(tesseract).resolve().parent / "tessdata"
    return default if (default / "ben.traineddata").exists() else None


def _language_spec(tessdata: Path | None) -> str:
    if tessdata is not None and (tessdata / "eng.traineddata").exists():
        return "ben+eng"
    return "ben"


def ocr_available() -> bool:
    """True when pdftoppm + tesseract + Bengali data are all present."""
    tesseract = _find_tool("tesseract")
    if tesseract is None or _find_tool("pdftoppm") is None:
        return False
    return _tessdata_dir(tesseract) is not None


def ocr_image(png_bytes: bytes) -> str:
    """OCR one rendered page image (PNG bytes) to text."""
    tesseract = _find_tool("tesseract")
    if tesseract is None:
        raise OcrError("tesseract executable not found")
    tessdata = _tessdata_dir(tesseract)
    if tessdata is None and os.environ.get("OCR_TESSDATA_DIR"):
        raise OcrError("OCR_TESSDATA_DIR does not contain ben.traineddata")
    argv = [tesseract]
    if tessdata is not None:
        argv += ["--tessdata-dir", str(tessdata)]
    argv += ["-l", _language_spec(tessdata), "stdin", "stdout"]
    try:
        returncode, stdout, stderr = _run_command(argv, input_bytes=png_bytes)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OcrError(f"tesseract invocation failed: {exc}") from exc
    if returncode != 0:
        detail = stderr.decode("utf-8", errors="replace").strip()[:500]
        raise OcrError(f"tesseract exited {returncode}: {detail}")
    return stdout.decode("utf-8", errors="replace")


def ocr_pdf_page(pdf_path: Path, page_number: int, *, dpi: int = 300) -> str:
    """Render and OCR one 1-based page of an image-only PDF."""
    pdftoppm = _find_tool("pdftoppm")
    if pdftoppm is None:
        raise OcrError("pdftoppm (poppler) not found")
    if page_number < 1:
        raise OcrError(f"page_number must be >= 1, got {page_number}")
    with tempfile.TemporaryDirectory(prefix="nctb-ocr-") as tmp:
        prefix = str(Path(tmp) / "page")
        argv = [
            pdftoppm,
            "-png",
            "-r",
            str(dpi),
            "-f",
            str(page_number),
            "-l",
            str(page_number),
            str(pdf_path),
            prefix,
        ]
        try:
            returncode, _stdout, stderr = _run_command(argv)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise OcrError(f"pdftoppm invocation failed: {exc}") from exc
        if returncode != 0:
            detail = stderr.decode("utf-8", errors="replace").strip()[:500]
            raise OcrError(f"pdftoppm exited {returncode}: {detail}")
        rendered = sorted(Path(tmp).glob("page*.png"))
        if not rendered:
            raise OcrError(f"pdftoppm produced no image for page {page_number}")
        return ocr_image(rendered[0].read_bytes())
