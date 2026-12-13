"""PgVectorLane — the pgvector dense lane behind the VectorIndex contract.

``search`` mirrors :class:`bangla_gpt_api.retrieval.vector.VectorIndex`
exactly (same signature, Hit shape, similarity ordering) so HybridIndex
fusion cannot tell which backend served the vector hits. The store is
duck-typed (``PgVectorStore`` in generation.py): this module imports no
database code, keeping retrieval below the db/services boundary — the
engine and generation binding are assembled one layer up
(``initialize/dependencies.py``), like the cross-encoder stage.

Filters the store cannot express in SQL (book, year — not columns of
``rag_vector_chunks``) are applied by over-fetching and post-filtering
with the shared metadata matcher. Rows whose chunk_id is not in the
loaded corpus are skipped: a generation/corpus mismatch degrades to
fewer hits, never to fabricated ones. Boot-time identity/count checks
live in the wiring layer, where they refuse loudly instead.
"""

from __future__ import annotations

from typing import Any

from bangla_gpt_api.curriculum.models import Chunk
from bangla_gpt_api.retrieval.bm25 import Hit
from bangla_gpt_api.retrieval.embedding import Embedder
from bangla_gpt_api.retrieval.metadata import matches_metadata

_OVERFETCH_FACTOR = 3


class PgVectorLane:
    """Dense lane serving exact-cosine hits from one pgvector generation."""

    def __init__(self, chunks: list[Chunk], embedder: Embedder, store: Any) -> None:
        self.chunks = chunks
        self.embedder = embedder
        self.store = store
        self._by_id: dict[str, Chunk] = {c.id: c for c in chunks}

    def search(
        self,
        query: str,
        *,
        class_level: int | None = None,
        subject: str | None = None,
        chapter: str | None = None,
        book: str | None = None,
        year: int | None = None,
        top_k: int = 4,
        min_score: float = 0.0,
    ) -> list[Hit]:
        # Mirror VectorIndex: asymmetric embedders prefer embed_query.
        embed_query = getattr(self.embedder, "embed_query", None)
        qv = (embed_query or self.embedder.embed)([query])[0]
        needs_post_filter = book is not None or year is not None
        fetch_k = top_k * _OVERFETCH_FACTOR if needs_post_filter else top_k
        rows = self.store.search(
            qv,
            top_k=fetch_k,
            class_level=class_level,
            subject=subject,
            chapter=chapter,
        )
        hits: list[Hit] = []
        for chunk_id, distance in rows:
            chunk = self._by_id.get(chunk_id)
            if chunk is None:
                continue  # generation/corpus mismatch: never fabricate a hit
            if needs_post_filter and not matches_metadata(
                chunk.meta,
                class_level=class_level,
                subject=subject,
                chapter=chapter,
                book=book,
                year=year,
            ):
                continue
            score = 1.0 - float(distance)
            if score > min_score:
                hits.append(Hit(chunk=chunk, score=round(score, 4)))
        hits.sort(key=lambda hit: (-hit.score, hit.chunk.id))
        return hits[:top_k]
