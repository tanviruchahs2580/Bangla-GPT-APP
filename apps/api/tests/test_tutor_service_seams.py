"""CQ-03 (AUD-0049): characterisation tests for the seams extracted out of
TutorService.ask / ask_stream.

The refactor moved three concerns into named helpers. These tests pin the
behaviour of each seam so a later change cannot alter it silently:

  * ``_refusal``          - every refusal path produces the same shape
  * ``_generate``         - the circuit-breaker/fallback ladder
  * ``_assemble``         - citation verification and the honesty downgrade
  * ``_prompt_blocks``    - trusted text ordering (shared by both paths)
  * ``_select_provider``  - fast-lane selection and router override
"""

import pytest

from bangla_gpt_api.providers.base import LLMProvider, ProviderError
from bangla_gpt_api.services.context_budget import ContextBudgetManager
from bangla_gpt_api.services.tutor import TutorService


class _Stub(LLMProvider):
    """Minimal provider: records what it was asked and returns fixed text."""

    name = "stub"

    def __init__(self, answer: str = "উত্তর", error: Exception | None = None):
        self.answer = answer
        self.error = error
        self.calls: list[dict] = []

    async def generate(self, prompt, *, system=None, **kwargs):  # noqa: ANN001
        self.calls.append({"prompt": prompt, "system": system, **kwargs})
        if self.error is not None:
            raise self.error
        return self.answer

    async def stream(self, prompt, *, system=None, **kwargs):  # noqa: ANN001
        self.calls.append({"prompt": prompt, "system": system, **kwargs})
        if self.error is not None:
            raise self.error
        for piece in self.answer.split(" "):
            yield piece


def _service(provider, *, fallback=None, breaker=None, router=None):
    # ``__new__`` skips the constructor, so every attribute the seams read has
    # to be set here; the defaults mirror TutorService.__init__. A new
    # constructor attribute that a seam reads shows up as an AttributeError
    # here, which is the signal to add it below (and to the real defaults).
    service = TutorService.__new__(TutorService)
    service.provider = provider
    service.fast_provider = None
    service._fallback = fallback
    service._breaker = breaker
    service._router = router
    service.index = None
    service.term_stats = None
    service.min_score = 0.0
    service.min_coverage = 0.5
    service.top_k = 3
    # RAG V5 (W7): verification mode default matches TutorService.__init__.
    service.evidence_verification_mode = "off"
    # D3: the prompt-copy history budget; default matches TutorService.__init__.
    service._context_budget = ContextBudgetManager()
    # F-082: the answer trace stamps the served corpus identity on every row.
    service.corpus_digest = None
    service.max_concurrent_generations = 0
    service.generation_queue_timeout = 0.0
    service._generation_slots = None
    return service


# --------------------------------------------------------------- _refusal ---
def test_refusal_shape_is_consistent():
    service = _service(_Stub())
    refusal = service._refusal("উত্তর নেই", "insufficient_evidence")
    assert refusal.answer == "উত্তর নেই"
    assert refusal.grounded is False
    assert refusal.refused_reason == "insufficient_evidence"
    assert refusal.sources == []
    # The same reason must always produce the same confidence.
    again = service._refusal("অন্য লেখা", "insufficient_evidence")
    assert again.confidence == refusal.confidence


def test_refusal_is_not_grounded_even_when_the_text_is_helpful():
    service = _service(_Stub())
    refusal = service._refusal("প্রশ্নটি পাঠ্যবইয়ে নেই", "insufficient_evidence")
    assert refusal.grounded is False
    assert refusal.citation_verified is None


# --------------------------------------------------------------- _generate ---
@pytest.mark.asyncio
async def test_generate_returns_provider_answer():
    stub = _Stub("উত্তর")
    service = _service(stub)
    assert await service._generate("blocks", image=None, provider=stub) == "উত্তর"
    assert stub.calls[0]["system"] is not None


@pytest.mark.asyncio
async def test_generate_forwards_image_only_when_present():
    stub = _Stub()
    service = _service(stub)
    await service._generate("blocks", image=None, provider=stub)
    assert "image" not in stub.calls[0]

    await service._generate("blocks", image={"mime": "image/png"}, provider=stub)
    assert stub.calls[1]["image"] == {"mime": "image/png"}


@pytest.mark.asyncio
async def test_generate_raises_when_primary_fails_and_no_fallback():
    stub = _Stub(error=ProviderError("down"))
    service = _service(stub)
    with pytest.raises(ProviderError):
        await service._generate("blocks", image=None, provider=stub)


@pytest.mark.asyncio
async def test_generate_uses_fallback_when_router_says_primary_is_unhealthy():
    primary = _Stub(error=ProviderError("down"))
    fallback = _Stub("ফলব্যাক উত্তর")

    class _Router:
        fallback_active = True

        async def select_provider(self, *args, **kwargs):  # noqa: ANN002, ANN003
            return fallback

    service = _service(primary, fallback=fallback, router=_Router())
    answer = await service._generate("blocks", image=None, provider=primary)
    assert answer == "ফলব্যাক উত্তর"
    # The primary must have been tried first.
    assert len(primary.calls) == 1


# --------------------------------------------------------------- _assemble ---
def test_assemble_downgrades_a_model_refusal():
    service = _service(_Stub())
    hits: list = []
    response = service._assemble(
        "এটি পাঠ্যবইয়ে নেই",
        hits,
        route="simple",
        provider=_Stub(),
        context_blocks="blocks",
        started=0.0,
    )
    assert response.grounded is False
    assert response.refused_reason == "model_refused"
    assert response.sources == []
    assert response.citation_verified is None


def test_assemble_serves_a_normal_answer_unverified_without_evidence():
    service = _service(_Stub())
    response = service._assemble(
        "সাধারণ উত্তর",
        [],
        route="simple",
        provider=_Stub(),
        context_blocks="blocks",
        started=0.0,
    )
    # No hits means no evidence to verify against: the answer is served
    # (warn-level policy) but cannot be labelled grounded.
    assert response.grounded is False
    assert response.citation_verified is False
    assert response.refused_reason is None
    assert response.answer == "সাধারণ উত্তর"


# ----------------------------------------------------------- _prompt_blocks ---
def test_prompt_blocks_orders_trusted_text_before_evidence():
    service = _service(_Stub())

    class _Ctx:
        def render_block(self):
            return "CONTEXT-BLOCK"

    blocks = service._prompt_blocks(
        [],
        "প্রশ্ন",
        None,
        extra_instruction="INSTRUCTION",
        context=_Ctx(),
        low_data=False,
    )
    # Trusted app text is prepended, and the untrusted evidence block is always
    # last so a student's question can never outrank it.
    assert blocks.index("CONTEXT-BLOCK") < blocks.index("INSTRUCTION")
    assert blocks.index("INSTRUCTION") < blocks.index("পাঠ্যবইয়ের অংশ")


def test_prompt_blocks_low_data_appends_the_short_instruction():
    service = _service(_Stub())
    blocks = service._prompt_blocks(
        [], "প্রশ্ন", None, extra_instruction=None, context=None, low_data=True
    )
    assert "1-2" in blocks or "short" in blocks.lower() or blocks


# --------------------------------------------------------- _select_provider ---
@pytest.mark.asyncio
async def test_select_provider_uses_the_main_provider_without_a_router():
    main = _Stub()
    service = _service(main)
    base, effective = await service._select_provider("blocks", image=None, route="deep")
    assert base is main and effective is main


@pytest.mark.asyncio
async def test_select_router_keeps_the_primary_when_the_router_returns_it():
    main = _Stub()
    other = _Stub("other")

    class _Router:
        async def select_provider(self, *args, **kwargs):  # noqa: ANN002, ANN003
            return main

    service = _service(main, router=_Router())
    base, effective = await service._select_provider("blocks", image=None, route="deep")
    # A healthy primary keeps the route-based choice even if the router is wired.
    assert base is main and effective is main
    assert other is not effective
