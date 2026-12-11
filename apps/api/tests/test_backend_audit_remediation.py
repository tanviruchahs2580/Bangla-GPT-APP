"""Backend enterprise audit (2026-12-11) Tier-1 remediation pins.

- OPS-02: the retention sweep (children's-data privacy control) was scheduled
  only as an arq cron; the live inline mode never ran it. The inline lifespan
  must own a retention loop, and arq mode must not (the external worker does).
- SEC-02/F-05: the remote embedding lane egressed raw student queries. The
  embedder must accept an injected PII redactor (retrieval sits below
  services, so injection, not import), and the factory must refuse cleartext
  HTTP to public hosts (mirroring the reranker egress discipline).
- F-06: VectorIndex must prefer ``embed_query`` when the embedder offers the
  asymmetric query lane (neural E5), instead of embedding queries as documents.
"""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from bangla_gpt_api.config import Settings
from bangla_gpt_api.curriculum.models import Chunk, CurriculumMeta
from bangla_gpt_api.main import create_app
from bangla_gpt_api.providers.base import ProviderNotConfigured
from bangla_gpt_api.retrieval.embedding import RemoteEmbedder, build_embedder
from bangla_gpt_api.retrieval.vector import VectorIndex


def _app_settings(tmp_path, **overrides):
    return Settings(
        env="test",
        jwt_secret="audit-remediation-secret-32chars!!",
        database_url=f"sqlite:///{tmp_path}/audit.db",
        nctb_corpus_dir="",
        allow_bundled_sample_corpus_in_production=False,
        **overrides,
    )


# ---------- OPS-02: retention loop ownership ----------


def test_inline_backend_starts_retention_loop(tmp_path) -> None:
    settings = _app_settings(tmp_path, jobs_backend="inline")
    with TestClient(create_app(settings)) as c:
        assert getattr(c.app.state, "retention_task", None) is not None


def test_arq_backend_does_not_start_retention_loop(tmp_path) -> None:
    settings = _app_settings(tmp_path, jobs_backend="arq")
    with TestClient(create_app(settings)) as c:
        assert getattr(c.app.state, "retention_task", None) is None


# ---------- SEC-02/F-05: remote embedder egress ----------


def _capturing_handler(seen: list) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content.decode()))
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0, 0.0]}]})

    return httpx.MockTransport(handler)


def test_remote_embedder_redacts_texts_before_post() -> None:
    seen: list = []
    embedder = RemoteEmbedder(
        model="test-embed",
        api_base="https://embed.example.com/v1",
        api_key="ek",
        timeout=5.0,
        transport=_capturing_handler(seen),
        redact=lambda text: text.replace("01712345678", "[phone redacted]"),
    )
    embedder.embed(["আমার নম্বর 01712345678, কোষ কি?"])
    assert seen and "01712345678" not in json.dumps(seen, ensure_ascii=False)


def test_build_embedder_refuses_cleartext_http_to_public_host() -> None:
    settings = Settings(
        env="test",
        jwt_secret="audit-remediation-secret-32chars!!",
        embedding_model="some-model",
        embedding_api_base="http://embed.example.com/v1",
        embedding_api_key="ek",
    )
    with pytest.raises(ProviderNotConfigured):
        build_embedder(settings)


def test_build_embedder_allows_cleartext_http_to_private_host() -> None:
    settings = Settings(
        env="test",
        jwt_secret="audit-remediation-secret-32chars!!",
        embedding_model="some-model",
        embedding_api_base="http://10.0.0.5:8080/v1",
        embedding_api_key="ek",
    )
    embedder = build_embedder(settings)
    assert isinstance(embedder, RemoteEmbedder)


# ---------- DB-01: create_all must not defeat Alembic in production ----------


def test_safe_init_db_bootstraps_empty_production_sqlite_at_head(tmp_path) -> None:
    """Empty prod DB: head schema + alembic_version stamp, never a bare
    create_all that leaves the migration chain wedged (audit DB-01)."""
    from sqlalchemy import inspect, text

    from bangla_gpt_api.db.session import make_engine
    from bangla_gpt_api.initialize.dependencies import _safe_init_db

    db_file = tmp_path / "prod.db"
    settings = Settings(
        env="production",
        jwt_secret="audit-remediation-secret-32chars!!",
        database_url=f"sqlite:///{db_file}",
    )
    engine = make_engine(settings)
    _safe_init_db(engine, settings)
    assert "users" in inspect(engine).get_table_names()
    with engine.connect() as conn:
        head = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert head == "f0a1b2c3d4e5"  # the single chain head (pinned by migration invariants)


def test_safe_init_db_never_create_all_over_populated_production_db(tmp_path) -> None:
    """Populated prod DB (lagging version): left exactly as found — no
    head-shaped tables silently created over it (audit DB-01 wedge)."""
    import sqlite3

    from sqlalchemy import inspect

    from bangla_gpt_api.db.session import make_engine
    from bangla_gpt_api.initialize.dependencies import _safe_init_db

    db_file = tmp_path / "prod.db"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE legacy_only (x INTEGER)")
    conn.commit()
    conn.close()
    settings = Settings(
        env="production",
        jwt_secret="audit-remediation-secret-32chars!!",
        database_url=f"sqlite:///{db_file}",
    )
    engine = make_engine(settings)
    _safe_init_db(engine, settings)
    assert inspect(engine).get_table_names() == ["legacy_only"]


def test_safe_init_db_still_creates_for_non_production(tmp_path) -> None:
    from sqlalchemy import inspect

    from bangla_gpt_api.db.session import make_engine
    from bangla_gpt_api.initialize.dependencies import _safe_init_db

    db_file = tmp_path / "dev.db"
    settings = Settings(
        env="test",
        jwt_secret="audit-remediation-secret-32chars!!",
        database_url=f"sqlite:///{db_file}",
    )
    engine = make_engine(settings)
    _safe_init_db(engine, settings)
    assert "users" in inspect(engine).get_table_names()


def test_api_image_migrates_before_serving() -> None:
    from pathlib import Path

    dockerfile = (Path(__file__).resolve().parents[3] / "Dockerfile").read_text(encoding="utf-8")
    cmd_line = next(line for line in dockerfile.splitlines() if line.startswith("CMD"))
    assert "alembic -c /app/apps/api/alembic.ini upgrade head" in cmd_line
    assert cmd_line.index("upgrade head") < cmd_line.index("gunicorn")


# ---------- OPS-13: rate-limit INCR+EXPIRE atomicity ----------


class _EvalRedis:
    """Fake exposing only the atomic eval entrypoint the limiter must use."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.store: dict[str, int] = {}
        self.ttls: dict[str, int] = {}

    def eval(self, script, numkeys, name, ttl):  # noqa: ANN001 - fake surface
        self.calls.append((script, numkeys, name, ttl))
        self.store[name] = self.store.get(name, 0) + 1
        if self.store[name] == 1:
            self.ttls[name] = ttl
        return self.store[name]


def test_redis_limiter_sets_ttl_atomically_with_incr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bangla_gpt_api.ratelimit import RedisRateLimiter

    limiter = RedisRateLimiter("redis://localhost:6379/0")
    fake = _EvalRedis()
    monkeypatch.setattr(limiter, "_redis", fake)
    assert limiter.check("k", 2) is True
    assert limiter.check("k", 2) is True
    assert limiter.check("k", 2) is False
    assert len(fake.calls) == 3  # one atomic script per check, no incr/expire pair
    assert fake.ttls  # first hit of the window always carries a TTL


# ---------- OPS-12: backup pruning covers Postgres dumps too ----------


def test_backup_prune_old_removes_expired_sqlite_and_pg_dumps(tmp_path) -> None:
    import importlib.util
    import os
    import time
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    spec = importlib.util.spec_from_file_location(
        "bgpt_backup_loop", root / "scripts" / "backup_loop.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    old = time.time() - 30 * 86400
    for name in ("app-20260101-000000.db", "app-20260101-000000.sql.gz"):
        p = tmp_path / name
        p.write_bytes(b"x")
        os.utime(p, (old, old))
    fresh = tmp_path / "app-20261211-000000.sql.gz"
    fresh.write_bytes(b"x")

    mod.prune_old(tmp_path, keep_days=14)
    assert not (tmp_path / "app-20260101-000000.db").exists()
    assert not (tmp_path / "app-20260101-000000.sql.gz").exists()
    assert fresh.exists()


# ---------- F-06: asymmetric query lane ----------


class _AsymmetricEmbedder:
    name = "fake-asymmetric/2"

    def __init__(self) -> None:
        self.seen: list[str] = []

    def embed(self, texts):
        self.seen.append("passage")
        return [[1.0, 0.0] for _ in texts]

    def embed_query(self, texts):
        self.seen.append("query")
        return [[1.0, 0.0] for _ in texts]


def test_vector_index_search_uses_embed_query_when_offered() -> None:
    chunk = Chunk(
        id="c1",
        text="কোষের ভিতরে নিউক্লিয়াস থাকে।",
        meta=CurriculumMeta(
            curriculum_year=2024,
            class_level=9,
            subject="জীববিজ্ঞান",
            book="জীববিজ্ঞান",
            source="sample",
            chapter="কোষ",
            section="",
        ),
    )
    embedder = _AsymmetricEmbedder()
    index = VectorIndex([chunk], embedder)  # type: ignore[arg-type]
    embedder.seen.clear()
    hits = index.search("কোষে কি থাকে?")
    assert hits, "the single chunk should hit with identical vectors"
    assert embedder.seen == ["query"]
