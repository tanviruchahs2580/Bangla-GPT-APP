"""Appendix-A vectors for the shared normalizer (MP-RAG-19 interim).

The shared form is the single stored+query form until WP-22 splits
display/index forms, so ZWJ/ZWNJ stripping (existing contract) is asserted
where the appendix assigns it to index_text.
"""

from __future__ import annotations

from bangla_gpt_api.retrieval.normalize import (
    normalize_nfkc,
    normalize_with_offsets,
)


# Vector 6/7/8: compatibility characters must survive (the MP-RAG-19 bug).
def test_subscripts_superscripts_fractions_preserved() -> None:
    assert normalize_nfkc("CO₂ ও H₂O") == "CO₂ ও H₂O"
    assert normalize_nfkc("x² + y² = r²") == "x² + y² = r²"
    assert normalize_nfkc("½ অংশ") == "½ অংশ"


def test_bangla_digits_preserved_in_stored_text() -> None:
    assert normalize_nfkc("৮ম শ্রেণি") == "৮ম শ্রেণি"


def test_invisible_word_joiner_removed_before_safety() -> None:
    assert normalize_nfkc("আত্ম\u2060হত্যা") == "আত্মহত্যা"


def test_khanda_ta_composes() -> None:
    assert normalize_nfkc("\u09a4\u09cd\u200d") == "\u09ce"


def test_nukta_order_repaired() -> None:
    # ড + vowel sign া + nukta -> ড + nukta + া
    assert normalize_nfkc("\u09a1\u09be\u09bc") == "\u09a1\u09bc\u09be"


def test_two_part_vowel_sign_composes_under_nfc() -> None:
    assert normalize_nfkc("\u0995\u09c7\u09be") == "\u0995\u09cb"


def test_offsets_form_applies_bangla_repairs() -> None:
    # The offsets (ingestion) form must match the query form for the
    # repairs, or stored chunks and queries tokenize differently.
    assert normalize_with_offsets("\u09a1\u09be\u09bc").text == "\u09a1\u09bc\u09be"
    assert normalize_with_offsets("\u09a4\u09cd\u200d").text == "\u09ce"
    for text in ("ডা\u09bc কথা", "আ\u09a4\u09cd\u200dমা"):
        assert normalize_with_offsets(text).text == normalize_nfkc(text), text


def test_offsets_form_preserves_superscript() -> None:
    result = normalize_with_offsets("x² + y²")
    assert result.text == "x² + y²"
    assert result.map_span(0, 1) == (0, 1)
