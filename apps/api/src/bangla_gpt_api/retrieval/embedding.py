"""RAG v2 -- embedder abstraction with a deterministic local fallback.

Contract (spec 4.3): "multilingual embeddings". Real multilingual embedding
MODELS are a human/infra decision: ``settings.embedding_model`` stays
empty in local/dev and the deterministic:class:`HashingEmbedder` serves the
vector lane. It is character n-gram hashing (no word tokenizer, so Bangla
grapheme clusters work directly), fixed-dimension, L2-normalised and fully
reproducible -- the same contract a real model must satisfy, so swapping in
a real embedder is a factory change, not a call-site change.
"""

import hashlib
import math
import re
import time
from collections.abc import Callable, Sequence
from typing import Protocol

import httpx

from bangla_gpt_api.providers.base import ProviderError, ProviderNotConfigured

# Letters+digits only: punctuation/hyphen n-grams are not semantic signal --
# they let a Latin gibberish string share trigrams ('-no', 'ot-') with Bengali
# curriculum text and score a fake vector hit (grounding guard).
_LETTERS_RE = re.compile(r"[^0-9A-Za-z\u0980-\u09FF]+")

_EMBED_DIM = 384
_EMBED_NGRAMS = (2, 3, 4)


class Embedder(Protocol):
    """Text -> fixed-dimension float vector(s)."""

    name: str

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def _l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


_BANGLA_CHAR_RE = re.compile(r"[\u0980-\u09FF]")


def compact_bigrams(text: str) -> set[str]:
    """Character bigrams of the punctuation-stripped, lowercased text."""
    compact = _LETTERS_RE.sub("", text.strip().lower())
    return {compact[i : i + 2] for i in range(max(len(compact) - 1, 0))}


def bengali_bigrams(text: str) -> set[str]:
    """Bigrams containing at least one Bangla codepoint.

    A phonetic-spelling or morphological variant of a Bangla query always
    shares Bangla characters with the matching text. Shared LATIN bigrams
    between a gibberish query and ASCII inside the curriculum (variables
    ``x y``, function names ``sin cos``) are coincidences, not evidence.
    """
    return {g for g in compact_bigrams(text) if _BANGLA_CHAR_RE.search(g)}


class HashingEmbedder:
    """Deterministic char-ngram hashing embedder (dependency-free stand-in).

    Each character n-gram increments one of ``dim`` buckets, then the vector
    is L2-normalised, so cosine similarity approximates character n-gram
    overlap -- this captures Bangla morphological variants (ভগ্নাংশের ~
    ভগ্নাংশ) without any model download. Many grams share one bucket, so
    unrelated texts keep a small positive cosine from collisions and the
    vector lane must never stand alone as evidence: HybridIndex gates
    vector-only candidates on shared Bangla bigrams (:func:`bengali_bigrams`).
    """

    name = "hash-ngram-local"

    def __init__(self, dim: int = _EMBED_DIM, ngrams: tuple[int, ...] = _EMBED_NGRAMS) -> None:
        self.dim = dim
        self.ngrams = ngrams

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        compact = _LETTERS_RE.sub("", text.strip().lower())
        for n in self.ngrams:
            for i in range(max(len(compact) - n + 1, 0)):
                gram = compact[i : i + n]
                digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
                h = int.from_bytes(digest, "big")
                vec[h % self.dim] += 1.0
        return _l2_normalize(vec)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


_REMOTE_RETRYABLE = frozenset({408, 429, 500, 502, 503, 504})
_REMOTE_MAX_ATTEMPTS = 3
_REMOTE_BATCH = 64


class RemoteEmbedder:
    """OpenAI-compatible ``/embeddings`` client (audit F-01/C2).

    Satisfies the same contract the local stand-in documents: fixed
    dimension, input-ordered batches, L2-normalisation on the way out. The
    corpus manifest check (:func:`_verify_embedder_identity`) applies to this
    lane too — a corpus measured with one embedder cannot be served with
    another; switching ``EMBEDDING_MODEL`` means rebuilding and re-measuring
    the corpus under the new name.
    """

    def __init__(
        self,
        *,
        model: str,
        api_base: str,
        api_key: str,
        timeout: float = 30.0,
        batch_size: int = _REMOTE_BATCH,
        transport: httpx.BaseTransport | None = None,
        on_dim_known: "Callable[[int], None] | None" = None,
        redact: "Callable[[str], str] | None" = None,
    ) -> None:
        # plain attribute, not a property: the Embedder protocol declares a
        # mutable `name: str`, which a read-only property would not satisfy
        self.name = f"remote:{model}"
        self.model = model
        self.api_base = api_base.rstrip("/")
        # dimension is discovered from the endpoint's first response; the
        # build-time manifest check skips the dim comparison until then, so
        # the factory installs `on_dim_known` — fired exactly once when the
        # dimension becomes known — to complete the identity check then
        # (audit F-3: the dim leg was dead in the remote lane).
        self.dim: int | None = None
        self.on_dim_known = on_dim_known
        self._api_key = api_key
        self._timeout = timeout
        self._batch_size = batch_size
        self._transport = transport  # test seam (httpx.MockTransport)
        # Egress discipline (audit SEC-02/F-05, 2026-12-11): student queries
        # are embedded through this lane, so an injected PII redactor is
        # applied to every text before it leaves the process. The redactor
        # is INJECTED (services.pii sits above retrieval in the
        # import-linter contracts; same pattern as the cross-encoder
        # reranker). The production wiring (initialize.dependencies) always
        # injects it; None keeps direct test construction usable.
        self._redact = redact

    def _client(self) -> "httpx.Client":
        return httpx.Client(
            base_url=self.api_base,
            headers={"Authorization": f"Bearer {self._api_key}"},
            timeout=self._timeout,
            transport=self._transport,
        )

    def _post(self, batch: list[str]) -> list[list[float]]:
        last_status = -1
        with self._client() as client:
            for attempt in range(_REMOTE_MAX_ATTEMPTS):
                response = client.post(
                    "/embeddings",
                    json={"model": self.model, "input": batch, "encoding_format": "float"},
                )
                if response.status_code in _REMOTE_RETRYABLE and attempt + 1 < _REMOTE_MAX_ATTEMPTS:
                    time.sleep(min(0.5 * 2**attempt, 4.0))
                    last_status = response.status_code
                    continue
                if response.status_code != 200:
                    detail = response.text[:200]
                    hint = (
                        f" (after {attempt + 1} attempts, last status {last_status})"
                        if last_status >= 0
                        else ""
                    )
                    raise ProviderError(
                        f"embedding endpoint returned {response.status_code}{hint}: {detail}"
                    )
                return self._parse(response.json(), expected=len(batch))
        raise ProviderError(
            "embedding endpoint exhausted retries"
        )  # pragma: no cover - _POST loop always returns or raises inside the attempts range

    def _parse(self, payload: object, expected: int) -> list[list[float]]:
        if not isinstance(payload, dict):
            raise ProviderError("embedding endpoint returned a non-object payload")
        rows = payload.get("data")
        if not isinstance(rows, list) or len(rows) != expected:
            raise ProviderError(
                f"embedding endpoint returned {len(rows) if isinstance(rows, list) else 'no'} "
                f"vectors for {expected} inputs"
            )
        vectors: list[list[float]] = []
        for row in rows:
            if not isinstance(row, dict):
                raise ProviderError("embedding endpoint returned a malformed vector row")
            vector = row.get("embedding")
            if (
                not isinstance(vector, list)
                or not vector
                or not all(isinstance(v, (int, float)) for v in vector)
            ):
                raise ProviderError("embedding endpoint returned a non-numeric vector")
            if self.dim is None:
                self.dim = len(vector)
                # audit F-3: the dimension is only NOW known — complete the
                # identity check the build-time pass had to skip (its dim leg
                # compared against None). A mismatch raises here, refusing to
                # serve a corpus with a foreign-dimension embedder.
                if self.on_dim_known is not None:
                    self.on_dim_known(self.dim)
            elif len(vector) != self.dim:
                raise ProviderError(
                    f"embedding endpoint changed dimensions mid-corpus ({self.dim} -> {len(vector)})"
                )
            vectors.append([float(v) for v in vector])
        return vectors

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if self._redact is not None:
            texts = [self._redact(text) for text in texts]
        vectors: list[list[float]] = []
        for start in range(0, len(texts), max(self._batch_size, 1)):
            batch = [texts[start + i] for i in range(min(self._batch_size, len(texts) - start))]
            vectors.extend(self._post(batch))
        return [_l2_normalize(v) for v in vectors]


def build_embedder(settings: object, *, redact: "Callable[[str], str] | None" = None) -> Embedder:
    """Factory: local hashing embedder unless a real model is configured.

    Naming ``EMBEDDING_MODEL`` selects :class:`RemoteEmbedder` and requires
    the endpoint+key to come with it (``EMBEDDING_API_BASE``/``KEY``) — a
    model name without a backend is a configuration error, not a silent
    downgrade to the hashing lane, whose similarity semantics are entirely
    different.

    The embedder identity is checked against the corpus manifest
    (F-129/RAG-11) in BOTH lanes: a corpus measured with embedder A and
    served with embedder B has different vectors for the same chunks, so the
    recorded retrieval numbers no longer describe the deployment.
    """
    # RAG V5 (W2): the neural lane is an explicit, non-default selection.
    # It is never a runtime fallback from anything, and nothing falls back
    # to it (V5 §8).
    provider = str(getattr(settings, "embedding_provider", "local") or "local").strip()
    if provider == "neural":
        from bangla_gpt_api.retrieval.neural_embedder import NeuralEmbedder

        model_id = str(getattr(settings, "embedding_model", "") or "").strip()
        if not model_id:
            raise ProviderNotConfigured("EMBEDDING_PROVIDER=neural needs EMBEDDING_MODEL set")
        revision = str(getattr(settings, "embedding_model_revision", "") or "").strip()
        dim = int(getattr(settings, "embedding_dimension", 0) or 0)
        if dim <= 0:
            raise ProviderNotConfigured(
                "EMBEDDING_PROVIDER=neural needs EMBEDDING_DIMENSION set to"
                " the model's exact output dimension"
            )
        embedder: Embedder = NeuralEmbedder(model_id=model_id, dim=dim, revision=revision)
        _verify_embedder_identity(settings, embedder)
        return embedder
    model = str(getattr(settings, "embedding_model", "") or "").strip()
    embedder = HashingEmbedder()
    if not model:
        embedder = HashingEmbedder()
    else:
        api_base = str(getattr(settings, "embedding_api_base", "") or "").strip()
        api_key = str(getattr(settings, "embedding_api_key", "") or "").strip()
        if not api_base or not api_key:
            raise ProviderNotConfigured(
                f"embedding model '{model}' needs EMBEDDING_API_BASE and EMBEDDING_API_KEY; "
                "leave EMBEDDING_MODEL empty for the local vector lane"
            )
        # Egress discipline (audit SEC-02/F-05): student queries leave the
        # process for this endpoint, so cleartext HTTP to the public
        # internet is refused at configuration time — mirroring the
        # cross-encoder reranker's rule (retrieval/reranker.py). Plain HTTP
        # stays legal for private-network literals/localhost/*.local.
        from bangla_gpt_api.retrieval.reranker import _endpoint_is_private_network

        if not api_base.lower().startswith("https://") and not _endpoint_is_private_network(
            api_base
        ):
            raise ProviderNotConfigured(
                f"EMBEDDING_API_BASE={api_base!r} must use https — student "
                "queries egress to it; plain HTTP is allowed only for "
                "private-network hosts (localhost, RFC-1918 literals, *.local)"
            )
        timeout = float(getattr(settings, "llm_timeout_seconds", 30.0) or 30.0)
        embedder = RemoteEmbedder(
            model=model, api_base=api_base, api_key=api_key, timeout=timeout, redact=redact
        )
    _verify_embedder_identity(settings, embedder)

    # audit F-3: the remote lane discovers its dimension from the first
    # embed response; the build-time check above compares the dim against
    # None there. Install the late leg: once dim is known, re-run the
    # manifest comparison and refuse on a mismatch.
    if isinstance(embedder, RemoteEmbedder):
        from pathlib import Path as _Path

        from bangla_gpt_api.nctb.manifest import corpus_manifest_path as _cmp
        from bangla_gpt_api.nctb.manifest import read_json as _read_json
        from bangla_gpt_api.retrieval.index_manifest import embedder_problems as _ep

        corpus_dir = str(getattr(settings, "nctb_corpus_dir", "") or "").strip()

        def _late_dim_check(dim: int, _corpus_dir: str = corpus_dir) -> None:
            if not _corpus_dir:
                return
            manifest_path = _cmp(_Path(_corpus_dir))
            if not manifest_path.exists():
                return
            declared = (_read_json(manifest_path).get("derived") or {}).get("embedder")
            problems = _ep(declared, name=embedder.name, dim=dim)
            if problems:
                raise ProviderNotConfigured(
                    f"the corpus at {_corpus_dir} was built and measured with a "
                    f"different embedder ({'; '.join(problems)}); the recorded "
                    "retrieval numbers would not describe this deployment"
                )

        embedder.on_dim_known = _late_dim_check
    return embedder


def _verify_embedder_identity(settings: object, embedder: Embedder) -> None:
    """Refuse to serve a manifest-pinned corpus with a different embedder."""
    from pathlib import Path

    corpus_dir = str(getattr(settings, "nctb_corpus_dir", "") or "").strip()
    if not corpus_dir:
        return
    from bangla_gpt_api.nctb.manifest import corpus_manifest_path, read_json
    from bangla_gpt_api.retrieval.index_manifest import embedder_problems

    manifest_path = corpus_manifest_path(Path(corpus_dir))
    if not manifest_path.exists():
        return
    declared = (read_json(manifest_path).get("derived") or {}).get("embedder")
    problems = embedder_problems(declared, name=embedder.name, dim=getattr(embedder, "dim", None))
    if problems:
        raise ProviderNotConfigured(
            f"the corpus at {corpus_dir} was built and measured with a different "
            f"embedder ({'; '.join(problems)}); the recorded retrieval numbers "
            "would not describe this deployment"
        )
