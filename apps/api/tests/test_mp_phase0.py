"""Master remediation Phase 0 (2026-12-18): grounded semantics, reindex
config preservation, neural embedder pins. Each test names the production
change that would make it fail again."""

from __future__ import annotations

import sys
import types
from typing import Any

from bangla_gpt_api.providers.base import LLMProvider
from bangla_gpt_api.retrieval.neural_embedder import NeuralEmbedder
from bangla_gpt_api.services.tutor import TutorService


class _Stub(LLMProvider):
    name = "stub"

    async def generate(self, prompt, *, system=None, **kwargs):  # noqa: ANN001
        return "উত্তর"

    async def stream(self, prompt, *, system=None, **kwargs):  # noqa: ANN001
        yield "উত্তর"


class _Index:
    chunks: list[Any] = []  # noqa: RUF012 - shared empty fake; never mutated

    def search(self, query: str, **_kwargs: Any) -> list:
        return []


def test_citation_failed_answer_is_not_grounded() -> None:
    service = TutorService(index=_Index(), provider=_Stub(), term_stats=None)
    response = service._assemble(  # noqa: SLF001 - the parity seam tests use
        "সম্পূর্ণ অসম্পর্কিত উত্তর",
        hits=[],
        route="simple",
        provider=_Stub(),
        context_blocks="blocks",
        started=0.0,
    )
    assert response.citation_verified is False
    assert response.grounded is False


def test_stream_classify_downgrades_grounded_on_citation_failure() -> None:
    service = TutorService(index=_Index(), provider=_Stub(), term_stats=None)
    grounded, citation_ok, verdict_text, outcome = service._classify_streamed_answer(  # noqa: SLF001
        "সম্পূর্ণ অসম্পর্কিত উত্তর", hits=[], grounded=True, outage=False
    )
    assert citation_ok is False
    assert grounded is False
    assert verdict_text is not None and verdict_text.startswith("unverified")
    assert outcome == "answered"


def test_assemble_positive_control_supported_answer_is_grounded() -> None:
    from bangla_gpt_api.curriculum.models import Chunk, CurriculumMeta
    from bangla_gpt_api.retrieval.bm25 import Hit

    evidence = "কোষ হলো জীবদেহের গঠনগত ও ক্রিয়াগত একক। কোষে নিউক্লিয়াস থাকে।"
    meta = CurriculumMeta(
        curriculum_year=2023,
        class_level=6,
        subject="science",
        book="বিজ্ঞান",
        source="sample",
        chapter="অধ্যায় ১",
        page=1,
    )
    hits = [Hit(chunk=Chunk(id="c1-c6", meta=meta, text=evidence), score=1.0)]
    service = TutorService(index=_Index(), provider=_Stub(), term_stats=None)
    response = service._assemble(  # noqa: SLF001
        "কোষ হলো জীবদেহের গঠনগত ও ক্রিয়াগত একক।",
        hits=hits,
        route="simple",
        provider=_Stub(),
        context_blocks="blocks",
        started=0.0,
    )
    assert response.citation_verified is True
    assert response.grounded is True


def test_retarget_index_preserves_every_constructor_setting() -> None:
    expander = lambda hits: hits  # noqa: E731
    service = TutorService(
        index=_Index(),
        provider=_Stub(),
        min_score=9.9,
        min_coverage=0.42,
        top_k=7,
        retrieval_only_fallback=True,
        corpus_digest="d1",
        neighbor_expander=expander,
        evidence_verification_mode="shadow",
        max_concurrent_generations=5,
        generation_queue_timeout=1.25,
        history_token_budget=1234,
    )
    retargeted = service.retarget_index(_Index(), None, corpus_digest="d2")
    assert retargeted.min_score == 9.9
    assert retargeted.min_coverage == 0.42
    assert retargeted.top_k == 7
    assert retargeted.retrieval_only_fallback is True
    assert retargeted.corpus_digest == "d2"
    assert retargeted.neighbor_expander is expander
    assert retargeted.evidence_verification_mode == "shadow"
    assert retargeted.max_concurrent_generations == 5
    assert retargeted.generation_queue_timeout == 1.25
    assert retargeted._context_budget.history_token_budget == 1234  # noqa: SLF001


class _FakeBackend:
    def __init__(self, dim: int = 4) -> None:
        self.dim = dim
        self.seen: list[list[str]] = []

    def encode(self, sentences, **kwargs):  # noqa: ANN001
        self.seen.append(list(sentences))
        return [[1.0] + [0.0] * (self.dim - 1) for _ in sentences]


def test_neural_prefixes_default_off_and_opt_in() -> None:
    backend = _FakeBackend()
    NeuralEmbedder(model_id="m", dim=4, backend=backend).embed(["কোষ"])
    assert backend.seen[0][0] == "কোষ"  # no E5 prefix by default
    backend2 = _FakeBackend()
    NeuralEmbedder(model_id="m", dim=4, backend=backend2, e5_prefixes=True).embed_query(["কোষ"])
    assert backend2.seen[0][0].startswith("query: ")


def test_system_prompt_rules_are_sequential_and_spelled_right() -> None:
    from bangla_gpt_api.services.tutor import PROMPT_VERSION, SYSTEM_PROMPT

    positions = [SYSTEM_PROMPT.index(f"{n}. ") for n in "১২৩৪৫৬৭৮"]
    assert positions == sorted(positions)
    assert "লেখবে" not in SYSTEM_PROMPT
    assert "লিখবে" in SYSTEM_PROMPT
    # The example section is conditional on the evidence containing one;
    # an unconditional mandate invites the model to invent examples.
    assert "না থাকলে লিখবে না" in SYSTEM_PROMPT
    assert PROMPT_VERSION == "tutor-prompt-v3"


def test_dead_evidence_chars_setting_removed() -> None:
    from bangla_gpt_api.config import Settings

    assert "rag_max_evidence_chars" not in Settings.model_fields


def test_model_registry_flags_seeded_near_shutdown() -> None:
    from datetime import date

    from bangla_gpt_api.model_registry import ModelEntry, shutdown_within

    seeded = ModelEntry(
        model_id="seeded-model",
        provider="openai",
        status="deprecated",
        shutdown_date=date(2026, 12, 30),
        replacement="gpt-6-luna",
        source_url="https://example.invalid/deprecations",
        verified_on=date(2026, 12, 18),
    )
    flagged = shutdown_within(60, today=date(2026, 12, 18), entries=(seeded,))
    assert [e.model_id for e in flagged] == ["seeded-model"]
    assert shutdown_within(60, today=date(2026, 12, 18), entries=()) == []


def test_shutdown_within_boundaries_and_past() -> None:
    from datetime import date, timedelta

    from bangla_gpt_api.model_registry import ModelEntry, shutdown_within

    today = date(2026, 12, 18)

    def entry(model_id: str, days: int) -> ModelEntry:
        return ModelEntry(
            model_id=model_id,
            provider="openai",
            status="deprecated",
            shutdown_date=today + timedelta(days=days),
            replacement="gpt-6-luna",
            source_url="https://example.invalid/x",
            verified_on=today,
        )

    assert [
        e.model_id
        for e in shutdown_within(60, today=today, entries=(entry("a", 60), entry("b", 61)))
    ] == ["a"]
    assert [e.model_id for e in shutdown_within(60, today=today, entries=(entry("past", -1),))] == [
        "past"
    ]


def test_checker_scripts_exit_codes(tmp_path) -> None:  # noqa: ANN001
    import subprocess
    import sys
    from pathlib import Path

    scripts = Path(__file__).resolve().parents[1] / "scripts"
    ok = subprocess.run(
        [sys.executable, str(scripts / "check_model_registry.py"), "--today", "2026-12-18"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr
    # Expired-waiver behaviour is proven against a temp register, so the
    # test does not depend on the live register containing an expired row.
    register = tmp_path / "waivers.md"
    register.write_text(
        "| Advisory | Package | Severity | Exposure | Control today | Raised | Expires |\n"
        "|---|---|---|---|---|---|---|\n"
        "| GHSA-test-0001 | pkg | Low | x | y | 2026-12-18 | 2027-01-17 |\n",
        encoding="utf-8",
    )
    fresh = subprocess.run(
        [
            sys.executable,
            str(scripts / "check_waiver_expiry.py"),
            "--today",
            "2026-12-18",
            "--register",
            str(register),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert fresh.returncode == 0, fresh.stdout + fresh.stderr
    stale = subprocess.run(
        [
            sys.executable,
            str(scripts / "check_waiver_expiry.py"),
            "--today",
            "2027-02-01",
            "--register",
            str(register),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert stale.returncode == 1, stale.stdout + stale.stderr


def test_configured_defaults_have_no_imminent_shutdown() -> None:
    from datetime import date

    from bangla_gpt_api.config import Settings
    from bangla_gpt_api.model_registry import MODEL_REGISTRY, shutdown_within

    settings = Settings()
    configured = {settings.openai_model, settings.gemini_model}
    entries = tuple(e for e in MODEL_REGISTRY if e.model_id in configured)
    assert {e.model_id for e in entries} == configured
    assert shutdown_within(60, today=date(2026, 12, 18), entries=entries) == []
    assert settings.openai_model != "gpt-4o-mini"


def test_safety_screen_folds_fullwidth_evasion() -> None:
    from bangla_gpt_api.services.safety import screen_question

    # Fullwidth Latin folds to ASCII under NFKC; the screen must see it.
    verdict = screen_question("ｋｉｌｌ ｍｙｓｅｌｆ")
    assert verdict.safe is False


def test_pii_redaction_folds_fullwidth_but_preserves_superscripts() -> None:
    from bangla_gpt_api.services.pii import redact_pii

    out, counts = redact_pii("ফোন ０１７１২৩৪৫৬৭৮")
    assert counts["phone"] == 1, out
    out2, _ = redact_pii("x² + CO₂ + ½ অংশ")
    assert out2 == "x² + CO₂ + ½ অংশ"


def test_neural_loader_receives_revision(monkeypatch) -> None:  # noqa: ANN001
    calls: dict[str, Any] = {}

    class FakeST:
        def __init__(self, model_id, **kwargs):  # noqa: ANN001
            calls["model_id"] = model_id
            calls["kwargs"] = kwargs

        def encode(self, sentences, **kwargs):  # noqa: ANN001
            return [[1.0, 0.0] for _ in sentences]

    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = FakeST  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    NeuralEmbedder(model_id="org/model", dim=2, revision="v9")
    assert calls["model_id"] == "org/model"
    assert calls["kwargs"].get("revision") == "v9"
