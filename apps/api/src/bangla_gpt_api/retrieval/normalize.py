"""One Bangla normalizer for ingestion, indexing and query analysis.

The corpus used to be ingested with NFC and queried with NFKC (F-133): a
document could be indexed in a form no query ever reproduces, and the two
policies were only comparable by hand. This module owns the single
definition; ``nctb.normalize`` (ingestion), ``retrieval.hybrid.tokenize``
(indexing/query analysis) and the tutor's query boundary all fold through it.

Whitespace is the one deliberate difference between the two callers: the
ingest form collapses runs and strips the edges because chunk text is stored
and hashed; the query form must not rewrite the student's own text, so
:func:`normalize_nfkc` keeps interior spacing and the ingest form applies
:func:`collapse_whitespace` on top of it.

:func:`normalize_with_offsets` additionally returns the map from normalized
characters back into the original text, which is what lets a highlight or a
citation point into the source page instead of a normalized copy.
"""

from __future__ import annotations

import re as _re
import unicodedata
from dataclasses import dataclass

#: Characters a renderer paints as nothing. They would otherwise defeat the
#: plain-substring safety, injection and citation regexes -- or split a
#: Bangla word in the middle of its own letters.
#:
#: SAFE-001 (2026-11-10 audit): the set held only ZWSP/ZWNJ/ZWJ/BOM, and the
#: audit verified that a WORD JOINER, SOFT HYPHEN, LEFT-TO-RIGHT MARK and
#: friends rode through the safety screen to the provider ("আত্ম" + U+2060 +
#: "হত্যা"). It now covers the invisible FORMAT characters: the soft hyphen,
#: the bidi marks and embedding/override controls, the zero-width run and the
#: invisible-operator block. Ranges are spelled out by codepoint so the next
#: addition is a one-line edit.
ZERO_WIDTH_CHARS = frozenset(
    "\u00ad"  # SOFT HYPHEN
    + "\u061c"  # ARABIC LETTER MARK
    + "\u180e"  # MONGOLIAN VOWEL SEPARATOR
    + "".join(chr(cp) for cp in range(0x200B, 0x2010))  # ZWSP..RLM (U+200B-U+200F)
    + "".join(chr(cp) for cp in range(0x202A, 0x202F))  # bidi embeddings/overrides
    + "".join(chr(cp) for cp in range(0x2060, 0x2065))  # WORD JOINER..INVISIBLE PLUS
    + "\ufeff"  # BOM / ZERO WIDTH NO-BREAK SPACE
)

BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def strip_zero_width(text: str) -> str:
    """Drop the invisible characters in :data:`ZERO_WIDTH_CHARS` only.

    The offset contract is unchanged by widening the set: a skipped
    character simply produces no output, so every produced character still
    maps back to the cluster that made it.
    """
    return "".join(char for char in text if char not in ZERO_WIDTH_CHARS)


_NUKTA_AFTER_VOWEL = _re.compile(r"([\u0995-\u09b9\u09ce])([\u09be-\u09cc\u09d7])\u09bc")


def _repair_nukta_order(text: str) -> str:
    """Move a nukta that follows a dependent vowel sign onto the consonant."""
    return _NUKTA_AFTER_VOWEL.sub(r"\1" + "\u09bc" + r"\2", text)


def normalize_nfkc(text: str) -> str:
    """The shared normalization: NFC plus Bangla repairs plus zero-width removal.

    The name is historical. Compatibility normalization (NFKC) is NOT used:
    it rewrites superscripts, subscripts and vulgar fractions (`x²` -> `x2`,
    `CO₂` -> `CO2`, `½` -> `1⁄2`), destroying science/maths meaning in stored
    evidence and student questions. NFC composes Bangla two-part vowel signs
    and decomposes composition-excluded nukta letters without touching
    compatibility characters. Order matters: the khanda-ta repair must run
    before zero-width stripping, which would drop the ZWJ it keys on.
    """
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("\u09a4\u09cd\u200d", "\u09ce")  # khanda ta
    normalized = _repair_nukta_order(normalized)
    normalized = strip_zero_width(normalized)
    return unicodedata.normalize("NFC", normalized)


def collapse_whitespace(text: str) -> str:
    """Collapse every whitespace run to one space and strip the edges."""
    return " ".join(text.split())


@dataclass(frozen=True)
class NormalizedText:
    """Normalized text plus its map back into the original string.

    ``offsets[i]`` is the half-open ``(start, end)`` range in the original
    text that produced ``text[i]``; ranges are non-decreasing. A collapsed
    whitespace run maps its single space to the whole run, so
    :meth:`map_span` returns the original run. ``cluster_starts`` lists the
    output index at which each normalization cluster begins, which is the
    granularity at which the map is exact: a cluster's source range and its
    produced characters correspond as a unit.
    """

    text: str
    offsets: tuple[tuple[int, int], ...]
    cluster_starts: tuple[int, ...] = ()

    def map_span(self, start: int, end: int) -> tuple[int, int] | None:
        """Original range for normalized ``text[start:end]``; None if empty."""
        if start >= end or not self.offsets:
            return None
        start = max(start, 0)
        end = min(end, len(self.offsets))
        if start >= end:
            return None
        return self.offsets[start][0], self.offsets[end - 1][1]


def _is_combining(char: str) -> bool:
    return unicodedata.category(char).startswith("M")


def normalize_with_offsets(text: str, *, ascii_digits: bool = False) -> NormalizedText:
    """Normalize and keep the map from output characters to the input.

    NFC plus the Bangla repairs (nukta order per cluster; khanda-ta fused
    when its ZWJ arrives) are applied per *cluster* (a base character plus
    its combining marks), so this form matches :func:`normalize_nfkc`
    byte-for-byte; ``test_w2_corpus_normalize`` asserts exactly that on
    mixed fixtures, including the repair vectors.

    A cluster's input range is split across its output characters in
    proportion, so a length-preserving cluster maps 1:1 while a
    decomposition (one input character becoming several, e.g. ``ড়`` ->
    ``ড`` + nukta) still points every output character at the same source
    character. Mapping is exact at cluster granularity: a nukta/vowel swap
    inside a cluster maps at cluster level, not per character.
    """
    out: list[str] = []
    offsets: list[tuple[int, int]] = []
    cluster_starts: list[int] = []
    index = 0
    total = len(text)
    pending_space: tuple[int, int] | None = None
    while index < total:
        char = text[index]
        if char.isspace():
            run_end = index
            while run_end < total and text[run_end].isspace():
                run_end += 1
            if out:
                pending_space = (index, run_end)
            index = run_end
            continue
        if char in ZERO_WIDTH_CHARS:
            # Khanda ta: ত + virama + ZWJ composes to ৎ. The ZWJ would
            # normally be stripped, so fuse here; the fused character maps
            # to the whole three-codepoint source range.
            if (
                char == "\u200d"
                and pending_space is None
                and len(out) >= 2
                and out[-2] == "\u09a4"
                and out[-1] == "\u09cd"
            ):
                out[-2:] = ["\u09ce"]
                offsets[-2:] = [(offsets[-2][0], index + 1)]
            index += 1
            continue
        cluster_end = index + 1
        while cluster_end < total and _is_combining(text[cluster_end]):
            cluster_end += 1
        cluster = _repair_nukta_order(unicodedata.normalize("NFC", text[index:cluster_end]))
        if pending_space is not None and out:
            out.append(" ")
            offsets.append(pending_space)
            cluster_starts.append(len(out) - 1)
        pending_space = None
        cluster_starts.append(len(out))
        cluster_len = cluster_end - index
        produced = len(cluster)
        for position, char_out in enumerate(cluster):
            start = index + (position * cluster_len) // produced
            end = index + ((position + 1) * cluster_len) // produced
            out.append(char_out)
            offsets.append((start, max(end, start + 1)))
        index = cluster_end
    if ascii_digits:
        out = [char.translate(BENGALI_DIGITS) for char in out]
    return NormalizedText(
        text="".join(out),
        offsets=tuple(offsets),
        cluster_starts=tuple(cluster_starts),
    )
