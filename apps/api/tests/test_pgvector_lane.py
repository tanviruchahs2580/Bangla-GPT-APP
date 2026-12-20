"""PgVectorLane: the pgvector dense lane behind the VectorIndex contract.

The lane must be interchangeable with the in-memory VectorIndex (same
``search`` signature, Hit shape, ordering) so HybridIndex fusion cannot
tell which backend served the vector hits. Store rows whose chunk_id is
not in the loaded corpus (generation/corpus mismatch) are skipped, never
fabricated into hits.
"""

from bangla_gpt_api.curriculum.models import Chunk, CurriculumMeta
from bangla_gpt_api.retrieval.embedding import HashingEmbedder
from bangla_gpt_api.retrieval.hybrid_index import HybridIndex
from bangla_gpt_api.retrieval.pgvector_lane import PgVectorLane


def _chunk(cid, text, *, subject="mathematics", book="গণিত", chapter="ভগ্নাংশ", cls=6):
    return Chunk(
        id=cid,
        text=text,
        meta=CurriculumMeta(
            curriculum_year=2025,
            class_level=cls,
            subject=subject,
            book=book,
            source="src1",
            chapter=chapter,
        ),
    )


class FakeStore:
    def __init__(self, rows):
        self.rows = rows  # [(chunk_id, distance)]
        self.calls = []

    def search(self, query_embedding, *, top_k, class_level=None, subject=None, chapter=None):
        self.calls.append(
            {"top_k": top_k, "class_level": class_level, "subject": subject, "chapter": chapter}
        )
        return self.rows[:top_k]


def _lane(store, chunks):
    return PgVectorLane(chunks, HashingEmbedder(), store)


def test_lane_maps_distances_to_similarity_hits():
    chunks = [_chunk("c1", "ভগ্নাংশের যোগ"), _chunk("c2", "জ্যামিতি উপপাদ্য")]
    store = FakeStore([("c1", 0.1), ("ghost", 0.2), ("c2", 0.9)])
    hits = _lane(store, chunks).search("ভগ্নাংশ", top_k=4)
    assert [h.chunk.id for h in hits] == ["c1", "c2"]  # unknown id skipped
    assert hits[0].score == 0.9  # similarity = 1 - distance


def test_lane_applies_min_score():
    chunks = [_chunk("c1", "ভগ্নাংশ")]
    store = FakeStore([("c1", 0.8)])
    assert _lane(store, chunks).search("ভগ্নাংশ", top_k=4, min_score=0.5) == []


def test_lane_passes_sql_filters_and_overfetches_for_book_year():
    chunks = [
        _chunk("c1", "ভগ্নাংশ", book="অন্য বই"),
        _chunk("c2", "ভগ্নাংশ যোগ", book="গণিত"),
    ]
    store = FakeStore([("c1", 0.1), ("c2", 0.2)])
    hits = _lane(store, chunks).search("ভগ্নাংশ", book="গণিত", top_k=1)
    assert [h.chunk.id for h in hits] == ["c2"]  # post-filtered, next fills in
    assert store.calls[0]["top_k"] == 3  # over-fetch when post-filtering


def test_lane_passes_subject_and_class_to_store():
    chunks = [_chunk("c1", "ভগ্নাংশ")]
    store = FakeStore([("c1", 0.1)])
    _lane(store, chunks).search("ভগ্নাংশ", class_level=6, subject="mathematics", top_k=2)
    call = store.calls[0]
    assert call["class_level"] == 6 and call["subject"] == "mathematics"
    assert call["top_k"] == 2  # no over-fetch without book/year


def test_pgvector_backend_refuses_sqlite_url():
    import pytest

    from bangla_gpt_api.config import Settings
    from bangla_gpt_api.initialize.dependencies import _build_pgvector_lane

    settings = Settings(_env_file=None, env="test", jwt_secret="x" * 48, database_url="sqlite://")
    with pytest.raises(RuntimeError, match="pgvector"):
        _build_pgvector_lane(settings, [], HashingEmbedder())


def test_default_vector_backend_is_memory():
    from bangla_gpt_api.config import Settings

    settings = Settings(_env_file=None, env="test", jwt_secret="x" * 48, database_url="sqlite://")
    assert settings.rag_vector_backend == "memory"


def test_hybrid_index_accepts_pgvector_lane():
    chunks = [
        _chunk("c1", "ভগ্নাংশের যোগ বিয়োগ শেখানো হয়"),
        _chunk("c2", "জ্যামিতির উপপাদ্য প্রমাণ"),
    ]
    lane = _lane(FakeStore([("c1", 0.05), ("c2", 0.4)]), chunks)
    index = HybridIndex(chunks, HashingEmbedder(), vector_lane=lane)
    assert index.vector is lane
    hits = index.search("ভগ্নাংশ যোগ", top_k=2)
    assert hits
    assert hits[0].chunk.id == "c1"
