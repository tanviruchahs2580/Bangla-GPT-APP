"""Application dependency construction.

Extracted from the monolithic ``main.py``. Builds every runtime dependency
(provider, index, tutor, database engine, admin bootstrap) and returns an
``AppContext`` plus all objects needed by the lifespan context — **no closure
capture**, all passed explicitly.

Returns a tuple so the caller can attach ``app.state.engine`` and pass
provider/engine to ``build_lifespan``.
"""

from __future__ import annotations

import inspect
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from bangla_gpt_api.auth.security import hash_password
from bangla_gpt_api.config import Settings
from bangla_gpt_api.curriculum.models import Chunk
from bangla_gpt_api.data.loader import load_sample_corpus
from bangla_gpt_api.db.models import Parent, User
from bangla_gpt_api.db.session import init_db, make_session_factory
from bangla_gpt_api.logging_config import json_log
from bangla_gpt_api.metrics import RAG_INDEX_BUILD_SECONDS, RAG_INDEX_CHUNKS
from bangla_gpt_api.retrieval.hybrid_index import HybridIndex  # noqa: F401 (re-exported for tests)
from bangla_gpt_api.retrieval.vocabulary import TermStats
from bangla_gpt_api.routers.deps import AppContext
from bangla_gpt_api.security import (
    encrypt_pii,
    encrypt_totp_secret,
    is_encrypted_pii,
    is_encrypted_totp_secret,
)
from bangla_gpt_api.services.tutor import TutorService

if TYPE_CHECKING:  # typing-only: never executed, so no import cycles
    from sqlalchemy.engine import Engine

    from bangla_gpt_api.caching import Cache
    from bangla_gpt_api.providers.base import LLMProvider
    from bangla_gpt_api.retrieval.base import RankingIndex
    from bangla_gpt_api.services.circuit_breaker import CircuitBreaker

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Validation helpers (called once at boot — fail-fast on bad config)
# ---------------------------------------------------------------------------


def validate_app_config(settings: Settings) -> None:
    """Validate rate-limit / jobs backends. Raises on any unsupported value."""
    if settings.rate_limit_backend not in ("memory", "redis"):
        raise RuntimeError(
            f"RATE_LIMIT_BACKEND={settings.rate_limit_backend!r} is not supported; "
            "use 'memory' or 'redis'"
        )
    if settings.rate_limit_backend == "redis" and not settings.redis_url:
        raise RuntimeError("RATE_LIMIT_BACKEND=redis requires REDIS_URL to be set")
    if settings.jobs_backend not in ("inline", "arq"):
        raise RuntimeError(
            f"JOBS_BACKEND={settings.jobs_backend!r} is not supported; use 'inline' or 'arq'"
        )


def validate_database_url(settings: Settings) -> None:
    """Ensure we are not silently using an in-memory DB in production."""
    url = settings.database_url.strip()
    if settings.is_production and (url in ("sqlite://", "sqlite:///:memory:") or ":memory:" in url):
        logger.critical(
            "production_in_memory_database",
            extra={"op": "config"},
        )
        raise RuntimeError(
            "DATABASE_URL must be a persistent store in production "
            "(e.g. sqlite:////data/app.db or PostgreSQL)"
        )


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------


def _prod_persistent_bootstrap(engine: Engine) -> None:
    """Schema bootstrap for a persistent production database (audit DB-01).

    `create_all` over a POPULATED production database is forbidden: it
    silently creates head-shaped tables while `alembic_version` lags,
    wedging the next `alembic upgrade` and defeating migration authority.
    So: a populated database is left exactly as found (Alembic owns it;
    the image CMD runs `alembic upgrade head` before gunicorn). A
    genuinely EMPTY database (fresh volume/file) gets the head schema via
    `create_all` — equivalent to a fresh migration chain, as pinned by
    `test_migrations_match_models` — PLUS an `alembic_version` stamp at
    the single head, so the chain is never wedged by construction.
    """
    from pathlib import Path

    from alembic.script import ScriptDirectory
    from sqlalchemy import inspect, text

    if inspect(engine).get_table_names():
        return
    init_db(engine)
    # Locate the migration scripts: repo layout (apps/api/alembic) or the
    # image layout (/app/alembic, WORKDIR). No settings/env coupling.
    here = Path(__file__).resolve()
    candidates = [
        *(ancestor / "alembic" for ancestor in here.parents),
        Path("/app/alembic"),
    ]
    script_dir = next((c for c in candidates if (c / "versions").is_dir()), None)
    if script_dir is None:
        logging.getLogger(__name__).warning(
            "alembic scripts not found; empty production DB created without "
            "version stamp — run `alembic upgrade head` before serving"
        )
        return
    heads = ScriptDirectory(dir=str(script_dir)).get_heads()
    if len(heads) != 1:
        raise RuntimeError(
            f"refusing to stamp production schema: expected one Alembic head, found {heads}"
        )
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS alembic_version "
                "(version_num VARCHAR(32) NOT NULL, PRIMARY KEY (version_num))"
            )
        )
        conn.execute(text("DELETE FROM alembic_version"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": heads[0]})


def _safe_init_db(engine: Engine, settings: Settings) -> None:
    """create_all tolerant of concurrent multi-worker boot (gunicorn -w N)."""
    prod_persistent = False
    try:
        from bangla_gpt_api.config import get_settings as _get_s

        s = settings or _get_s()
        url = s.database_url.strip()
        # Audit DB-01 (2026-12-11): persistent production databases
        # (Postgres OR a SQLite file) never receive a bare create_all —
        # see _prod_persistent_bootstrap. Non-production and in-memory
        # URLs keep the create_all convenience below.
        is_memory_sqlite = ":memory:" in url or url == "sqlite://"
        is_persistent = url.startswith("postgresql") or (
            url.startswith("sqlite") and not is_memory_sqlite
        )
        prod_persistent = bool(s.is_production and is_persistent)
    except Exception as exc:
        # Unresolvable settings must not stop table creation; the schema that
        # results is valid either way, so record why the check was skipped.
        logging.getLogger(__name__).debug("settings check skipped: %s", exc)
    if prod_persistent:
        _prod_persistent_bootstrap(engine)
        return
    # Retryable under concurrent multi-worker boot (gunicorn -w 2, the
    # shipped default): another worker simultaneously running create_all
    # makes this one see "database schema has changed" during reflection,
    # or "database is locked" while the DDL lock is held — measured as a
    # failing worker and a dead container (2026-10-24). create_all is
    # idempotent, so a bounded retry converges; anything else re-raises.
    retryable = ("already exists", "database schema has changed", "database is locked")
    last: Exception | None = None
    for _ in range(50):  # <= ~10s
        try:
            init_db(engine)
            return
        except Exception as exc:
            if not any(phrase in str(exc) for phrase in retryable):
                raise
            last = exc
            time.sleep(0.2)
    if last is not None:
        raise last


def _bootstrap_admin(session_factory: Callable[[], Session], settings: Settings) -> None:
    """Create the admin user if credentials are provided (idempotent)."""
    if not settings.admin_email or not settings.admin_password:
        return

    force_change = settings.force_admin_password_change
    db: Session = session_factory()
    try:
        admin_email = settings.admin_email.strip().lower()
        exists = db.execute(select(User).where(User.email == admin_email)).scalar_one_or_none()
        if exists is None:
            db.add(
                User(
                    email=admin_email,
                    password_hash=hash_password(settings.admin_password),
                    role="admin",
                    must_change_password=force_change,
                )
            )
            try:
                db.commit()
            except IntegrityError:
                # Another worker bootstrapped the same admin concurrently.
                db.rollback()
    finally:
        db.close()


def _sweep_plaintext_totp_seeds(session_factory: Callable[[], Session], settings: Settings) -> None:
    """BGPT-SEC-001 backfill: encrypt legacy plaintext MFA seeds at boot.

    The report requires existing plaintext seeds to be backfilled "safely
    before the application switches to encrypted-only reads". A bounded
    startup sweep runs with the full application configuration (the key is
    in hand, unlike an env-blind Alembic data migration), is idempotent
    (only un-prefixed rows are touched), and never disables an MFA account:
    a row that cannot be encrypted is left exactly as it was and counted in
    the log. Keyless deployments skip silently — the passthrough era is the
    documented dev behavior there.
    """
    if not settings.pii_enc_key:
        return
    db: Session = session_factory()
    try:
        rows = db.execute(select(User).where(User.totp_secret.is_not(None))).scalars().all()
        converted = 0
        for user in rows:
            if is_encrypted_totp_secret(user.totp_secret):
                continue
            user.totp_secret = encrypt_totp_secret(user.totp_secret, settings.pii_enc_key)
            converted += 1
        if converted:
            db.commit()
            json_log(
                logger,
                logging.INFO,
                "totp_seeds_backfilled",
                converted=converted,
                total=len(rows),
            )
    finally:
        db.close()


def _sweep_plaintext_phones(session_factory: Callable[[], Session], settings: Settings) -> None:
    """Audit SEC-08 (2026-12-11): encrypt legacy plaintext guardian phones.

    Any pilot that ran keyless before `PII_ENC_KEY` was set keeps guardian
    phones in cleartext in the DB and every backup indefinitely. Mirrors
    the TOTP-seed sweep above: bounded, idempotent (only un-prefixed rows
    touched), keyless deployments skip silently (documented dev era).
    """
    if not settings.pii_enc_key:
        return
    db: Session = session_factory()
    try:
        rows = db.execute(select(Parent).where(Parent.phone_enc.is_not(None))).scalars().all()
        converted = 0
        for parent in rows:
            if is_encrypted_pii(parent.phone_enc):
                continue
            parent.phone_enc = encrypt_pii(parent.phone_enc, settings.pii_enc_key)
            converted += 1
        if converted:
            db.commit()
            json_log(
                logger,
                logging.INFO,
                "guardian_phones_backfilled",
                converted=converted,
                total=len(rows),
            )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Provider / Index / Tutor construction
# ---------------------------------------------------------------------------
# NOTE: provider / fast_provider / circuit_breaker / fallback_provider are
# ACCEPTED AS PARAMETERS (not looked up here). This avoids a circular
# import (main → initialize → providers → main) and lets callers that
# monkeypatch ``main.get_provider`` retain control.


def _build_tutor(
    index: RankingIndex,
    provider: LLMProvider,
    fast_provider: LLMProvider | None,
    circuit_breaker: CircuitBreaker | None,
    fallback_provider: LLMProvider | None,
    term_stats: TermStats | None = None,
    *,
    retrieval_only_fallback: bool = False,
    corpus_digest: str | None = None,
    top_k: int = 3,
    min_coverage: float = 0.5,
    neighbor_expander: Callable[[list], list] | None = None,
    evidence_verification_mode: str = "off",
    history_token_budget: int = 4000,
) -> TutorService:
    """Construct the TutorService with optional circuit breaker + fallback.

    ``term_stats`` carries corpus document frequencies to the grounding gate
    (weighted content-term coverage). Optional: absence degrades the gate to
    uniform weights over content terms, never to a lie.

    ``retrieval_only_fallback`` (RAG-27) is the operator's degraded-mode flag:
    a provider outage answers with cited excerpts instead of the 502.

    ``corpus_digest`` (F-082) is stamped on every trace and citation so an
    answer names the corpus build that produced it.

    ``top_k``/``min_coverage`` come from settings (RAG_TOP_K /
    RAG_MIN_COVERAGE, audit D1) so the gate can be re-tuned after a measured
    eval run without a code change; the defaults are the shipped values.

    ``history_token_budget`` (D3) bounds the prompt COPY of conversation
    history in local-estimate tokens; retrieval keeps the full capped
    history. The default is the shipped value.
    """
    return TutorService(
        index=index,
        provider=provider,
        fast_provider=fast_provider,
        circuit_breaker=circuit_breaker,
        fallback_provider=fallback_provider,
        term_stats=term_stats,
        retrieval_only_fallback=retrieval_only_fallback,
        evidence_verification_mode=evidence_verification_mode,
        corpus_digest=corpus_digest,
        top_k=top_k,
        min_coverage=min_coverage,
        neighbor_expander=neighbor_expander,
        history_token_budget=history_token_budget,
    )


def _build_cross_encoder(settings: Settings) -> Any:
    """Assemble the cross-encoder stage (or None for the lexical default).

    Lives here, above the retrieval layer, so the PII redactor and the
    circuit breaker can be injected into the stage without retrieval
    importing services (import-linter: retrieval-does-not-reach-up).
    """
    from bangla_gpt_api.retrieval.reranker import (
        CrossEncoderReranker,
        build_cross_encoder_config,
    )
    from bangla_gpt_api.services.circuit_breaker import CircuitBreaker
    from bangla_gpt_api.services.pii import redact_pii

    config = build_cross_encoder_config(settings)
    if config is None:
        return None

    def _redact(text: str) -> str:
        redacted, _counts = redact_pii(text)
        return redacted

    return CrossEncoderReranker(
        config=config,
        redact=_redact,
        breaker=CircuitBreaker(failure_threshold=5, reset_timeout_seconds=30),
    )


def _build_pgvector_lane(settings: Settings, chunks: list, embedder: Any) -> Any:
    """Assemble the pgvector dense lane for the ACTIVE index generation.

    Loud refusals, never a silent fallback to the memory lane: pgvector
    mode without a PostgreSQL URL, without an activated generation, or
    with an embedder identity/dimension mismatch against the generation
    registry all refuse to boot. Assembled here (above retrieval) so the
    engine/session wiring stays out of the retrieval layer.
    """
    from bangla_gpt_api.db.session import make_engine, make_session_factory
    from bangla_gpt_api.retrieval.generation import GenerationManager, PgVectorStore
    from bangla_gpt_api.retrieval.pgvector_lane import PgVectorLane

    url = settings.database_url or ""
    if not url.startswith(("postgresql://", "postgresql+psycopg://")):
        raise RuntimeError(
            "Refusing to start: RAG_VECTOR_BACKEND=pgvector requires a "
            f"PostgreSQL DATABASE_URL (got {url.split('://')[0] or '<empty>'!r}); "
            "the pgvector lane cannot serve from SQLite."
        )
    engine = make_engine(settings)
    manager = GenerationManager(make_session_factory(engine))
    generation_id = manager.active_generation_id()
    if generation_id is None:
        raise RuntimeError(
            "Refusing to start: RAG_VECTOR_BACKEND=pgvector but no index "
            "generation is active (rag_active_generation is empty). Build and "
            "activate one first (scripts/build_index_generation.py)."
        )
    row = manager.get(generation_id)
    probe_dim = len(embedder.embed(["probe"])[0])
    if row is None or row.embedder_name != embedder.name or row.dimension != probe_dim:
        raise RuntimeError(
            "Refusing to start: active generation "
            f"{generation_id!r} was built with embedder "
            f"{getattr(row, 'embedder_name', None)!r}/dim {getattr(row, 'dimension', None)} "
            f"but the configured embedder is {embedder.name!r}/dim {probe_dim}. "
            "Rebuild the generation with the configured embedder."
        )
    store = PgVectorStore(engine, generation_id)
    expected = len({c.id for c in chunks})
    actual = store.count()
    if actual != expected:
        raise RuntimeError(
            "Refusing to start: active generation "
            f"{generation_id!r} holds {actual} vector rows for {expected} "
            "loaded chunks; the corpus and the generation disagree. "
            "Rebuild the generation from the served corpus."
        )
    json_log(
        logger,
        logging.INFO,
        "rag_pgvector_lane_active",
        generation_id=generation_id,
        chunks=expected,
    )
    return PgVectorLane(chunks, embedder, store)


def build_retrieval_index(
    settings: Settings,
    cache: Any,
    *,
    hybrid_index_cls: type[HybridIndex] | None = None,
) -> tuple[RankingIndex, TermStats | None, dict, Callable[[list], list] | None]:
    """One corpus load + one full index build, on a cache-wrapped index.

    Single source of truth for the retrieval build: ``build_dependencies``
    calls it at boot and ``POST /admin/reindex`` calls it for a hot corpus
    refresh (audit F-18), so the two paths cannot drift. Returns the
    cache-wrapped index, the *inner* term statistics (the caching wrapper
    proxies search results, not corpus statistics), the corpus identity
    record for the tutor's digest stamping, and the optional neighbor
    expander (None unless RAG_NEIGHBOR_EXPANSION is enabled).

    ``hybrid_index_cls`` keeps the historical test seam: callers that
    monkeypatch ``main.HybridIndex`` retain control at boot. The reindex
    endpoint deliberately does NOT take it — it is an operator action on the
    real pipeline.
    """
    chunks, corpus_identity = _load_corpus_chunks(settings)
    corpus_record = _served_corpus_identity(settings, chunks, corpus_identity)
    json_log(
        logger,
        logging.INFO,
        "rag_corpus_identity",
        corpus=corpus_identity,
        chunks=corpus_record["chunks"],
        digest=corpus_record["digest"],
        manifest_sha256=corpus_record["manifest_sha256"],
    )
    # Corpus identity is boot-level operational state: which corpus the
    # tutor actually serves, how many evidence chunks it has, and whether
    # a configured NCTB directory degraded to the bundled sample. Logged
    # and exported so the degradation is observable the moment it happens.
    json_log(
        logger,
        logging.INFO,
        "rag_corpus_loaded",
        corpus=corpus_identity,
        chunks=len(chunks),
        requested_dir=settings.nctb_corpus_dir or None,
    )
    RAG_INDEX_CHUNKS.labels(corpus=corpus_identity).set(len(chunks))
    if corpus_identity == "bundled-sample" and settings.nctb_corpus_dir:
        logger.warning(
            "rag_corpus_fallback: NCTB_CORPUS_DIR=%s produced no usable "
            "chunks; the tutor is serving the bundled sample corpus",
            settings.nctb_corpus_dir,
        )
    # F-016: the log line above and the metric made the degradation
    # visible, but a billable production deployment could still serve the
    # synthetic sample to children. _validate_corpus in main.py refuses the
    # "directory unset" case before this code runs; this is the second
    # door -- a configured directory that yields no usable chunks. The
    # production guard is a BOOT concern only: a deliberate admin reindex
    # of an already-guarded deployment re-runs the same corpus.
    if (
        corpus_identity == "bundled-sample"
        and settings.is_production
        and settings.has_billable_llm_provider
        and not settings.allow_bundled_sample_corpus_in_production
    ):
        raise RuntimeError(
            "Refusing to start: the tutor would serve the bundled "
            "synthetic sample corpus in production "
            f"(NCTB_CORPUS_DIR={settings.nctb_corpus_dir or '<unset>'!r} "
            "produced no usable chunks). Fix the corpus directory, or set "
            "ALLOW_BUNDLED_SAMPLE_CORPUS_IN_PRODUCTION=true for a "
            "deliberate offline demo."
        )

    from bangla_gpt_api.caching import RAG_CACHE_TTL_SECONDS, CachedRankingIndex
    from bangla_gpt_api.retrieval.embedding import build_embedder

    retrieval_mode = settings.retrieval_mode.strip().lower()
    index_build_started = time.perf_counter()
    if retrieval_mode == "hybrid":
        _hi_cls = hybrid_index_cls
        if _hi_cls is None:
            from bangla_gpt_api.retrieval.hybrid_index import HybridIndex as _real_hybrid

            _hi_cls = _real_hybrid
        # _hi_cls is resolved at runtime (mockable index in tests, real one in
        # production), so its constructor signature is not statically known.
        # The settings-shaped knobs (audit D1) are passed only to a class
        # whose signature declares them; test doubles keep the 2-arg form.
        shape_kwargs: dict[str, Any] = {
            name: value
            for name, value in {
                "rrf_k": settings.rag_rrf_k,
                "candidate_factor": settings.rag_candidate_factor,
                "proximity_window": settings.rag_proximity_window,
                # Retrieval engine v2, rerank stage: None keeps the lexical
                # ranker; cross_encoder validates its own configuration
                # (retrieval/reranker.py) and decorates the lexical ordering.
                # Assembled here (one layer up): the stage's redactor and
                # circuit breaker live in services, which retrieval must not
                # import (import-linter contract).
                "cross_encoder": _build_cross_encoder(settings),
            }.items()
            if name in inspect.signature(_hi_cls.__init__).parameters
        }
        # Audit SEC-02/F-05: the remote embedding lane egresses student
        # queries, so the production wiring injects the PII redactor
        # (retrieval must not import services — same pattern as the
        # cross-encoder above). The default local lane ignores it.
        from bangla_gpt_api.services.pii import redact_pii

        def _embed_redact(text: str) -> str:
            redacted, _counts = redact_pii(text)
            return redacted

        embedder = build_embedder(settings, redact=_embed_redact)
        # Dense-lane backend (config.rag_vector_backend): "memory" is the
        # served default; "pgvector" binds the lane to the ACTIVE index
        # generation and refuses loudly on any mismatch (see helper).
        vector_backend = settings.rag_vector_backend.strip().lower()
        if vector_backend == "pgvector":
            if "vector_lane" not in inspect.signature(_hi_cls.__init__).parameters:
                raise RuntimeError(
                    "Refusing to start: RAG_VECTOR_BACKEND=pgvector but the "
                    "retrieval index class does not accept a vector_lane."
                )
            shape_kwargs["vector_lane"] = _build_pgvector_lane(settings, chunks, embedder)
        elif vector_backend != "memory":
            raise RuntimeError(
                f"Refusing to start: unknown RAG_VECTOR_BACKEND {vector_backend!r} "
                "(expected 'memory' or 'pgvector')."
            )
        inner: RankingIndex = _hi_cls(chunks, embedder, **shape_kwargs)
    else:
        from bangla_gpt_api.retrieval.bm25 import BM25Index

        inner = BM25Index(chunks)
    index_build_seconds = time.perf_counter() - index_build_started
    # Boot cost is part of the retrieval architecture (full rebuild per
    # worker, deferred persistence): count it so a slow boot is
    # attributable in /metrics, not only in the boot log.
    RAG_INDEX_BUILD_SECONDS.labels(mode=retrieval_mode).observe(index_build_seconds)
    json_log(
        logger,
        logging.INFO,
        "rag_index_built",
        mode=retrieval_mode,
        chunks=len(chunks),
        build_seconds=round(index_build_seconds, 2),
    )

    index = CachedRankingIndex(inner, cache, ttl=RAG_CACHE_TTL_SECONDS)

    # Statistics come from the *inner* index: the caching wrapper proxies
    # search results, not corpus statistics.
    term_stats = getattr(inner, "term_stats", None)

    # Retrieval engine v2, expansion stage: OFF by default
    # (RAG_NEIGHBOR_EXPANSION=false). Built here where the corpus list lives;
    # when enabled the selected top evidence gains its same-section,
    # same-class neighbors before the grounding gate reads them
    # (retrieval/expansion.py) — the evidence budget and the gate thresholds
    # are unchanged.
    neighbor_expander = None
    if settings.rag_neighbor_expansion:
        from bangla_gpt_api.retrieval.expansion import build_neighbor_expander

        neighbor_expander = build_neighbor_expander(
            chunks, per_side=max(0, int(settings.rag_neighbor_per_side))
        )
    return index, term_stats, corpus_record, neighbor_expander


def _load_corpus_chunks(settings: Settings) -> tuple[list[Chunk], str]:
    """Load the NCTB corpus, falling back to the bundled sample corpus.

    Returns ``(chunks, identity)`` where ``identity`` names the corpus the
    index will serve — ``nctb`` or ``bundled-sample``. The identity is logged
    at boot and exported as a metric, because the failure this guards against
    is silent: an empty or mis-set ``NCTB_CORPUS_DIR`` used to degrade the
    tutor to the 78-chunk sample without any signal that anything had
    changed. A fallback is still correct behaviour (start small, never
    crash); it is just not allowed to be invisible anymore.
    """
    if settings.nctb_corpus_dir:
        from bangla_gpt_api.data.nctb_loader import load_nctb_corpus

        corpus_root = Path(settings.nctb_corpus_dir)
        chunks = load_nctb_corpus(
            corpus_root / "normalized",
            quality_report_path=corpus_root / "quality_report.json",
        )
        if chunks:
            return chunks, "nctb"
    return load_sample_corpus(), "bundled-sample"


def _served_corpus_identity(settings: Settings, chunks: list[Chunk], kind: str) -> dict:
    """Build-identifying record of the corpus the index was built from (F-082).

    ``digest`` is the tracked artifact digest when the corpus has chunk files
    on disk (the same recipe the boot log and ``check_corpus_manifest.py``
    verify), and the served-chunk digest otherwise. ``manifest_sha256`` names
    the quality report the build was verified against; it is None for corpora
    with no tracked artifacts (the bundled sample).
    """
    from bangla_gpt_api.nctb.manifest import sha256_file
    from bangla_gpt_api.retrieval.index_manifest import (
        chunk_files,
        corpus_digest,
        served_chunks_digest,
    )

    digest: str | None = None
    manifest_sha256: str | None = None
    corpus_root = Path(settings.nctb_corpus_dir) if settings.nctb_corpus_dir else None
    if corpus_root is not None:
        paths = chunk_files(corpus_root)
        if paths:
            digest = corpus_digest(paths)
        quality_report = corpus_root / "quality_report.json"
        if quality_report.is_file():
            manifest_sha256 = sha256_file(quality_report)
    if digest is None:
        digest = served_chunks_digest(chunks)
    return {
        "kind": kind,
        "chunks": len(chunks),
        "digest": digest,
        "manifest_sha256": manifest_sha256,
    }


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def build_dependencies(
    settings: Settings,
    cache: Cache,
    provider: LLMProvider | None,
    fast_provider: LLMProvider | None,
    circuit_breaker: CircuitBreaker | None,
    fallback_provider: LLMProvider | None,
    hybrid_index_cls: type[HybridIndex] | None = None,
    make_engine_fn: Callable[..., Any] | None = None,
) -> tuple[AppContext, LLMProvider | None, LLMProvider | None, Engine, Callable[[], Session]]:
    """Build all runtime dependencies.

    Parameters ``provider``, ``fast_provider``, ``circuit_breaker``,
    ``fallback_provider`` are passed from ``main.py`` so that callers that
    monkeypatch ``main.get_provider`` retain control.

    ``hybrid_index_cls`` and ``make_engine_fn`` are optional overrides that
    let callers that monkeypatch ``main.HybridIndex`` / ``main.make_engine``
    inject their own implementations. When *None* the function falls back
    to the real internal classes.

    Returns ``(ctx, provider, fast_provider, engine, session_factory)``.
    """
    # Validation (fail-fast)
    validate_app_config(settings)
    validate_database_url(settings)

    # Resolve monkey-patchable overrides
    _hi_cls = hybrid_index_cls
    _me_fn = make_engine_fn

    # --- Index construction (needs provider present) ---
    index: RankingIndex | None = None
    tutor: TutorService | None = None
    if provider is not None:
        # One corpus load + one index build, shared by boot AND the admin
        # reindex endpoint (audit F-18) so the two paths cannot drift.
        index, term_stats, corpus_record, neighbor_expander = build_retrieval_index(
            settings, cache, hybrid_index_cls=_hi_cls
        )
        # F-082: one identity record for the corpus the index serves. Logged
        # here, served by /admin/system/info and stamped on every answer trace
        # and citation, so an answer can be traced to the build that produced
        # it without correlating boot logs.
        tutor = _build_tutor(
            index,
            provider,
            fast_provider,
            circuit_breaker,
            fallback_provider,
            term_stats=term_stats,
            retrieval_only_fallback=settings.retrieval_only_fallback_enabled,
            corpus_digest=corpus_record["digest"],
            top_k=settings.rag_top_k,
            min_coverage=settings.rag_min_coverage,
            neighbor_expander=neighbor_expander,
            evidence_verification_mode=settings.evidence_verification_mode,
            history_token_budget=settings.chat_history_token_budget,
        )
    else:
        tutor = None
        corpus_record = None

    # --- Database ---
    if _me_fn is None:
        from bangla_gpt_api.db.session import make_engine as _real_make_engine

        _me_fn = _real_make_engine
    engine = _me_fn(settings)
    _safe_init_db(engine, settings)
    session_factory = make_session_factory(engine)

    # --- Admin bootstrap ---
    _bootstrap_admin(session_factory, settings)

    # --- TOTP seed backfill (BGPT-SEC-001) ---
    _sweep_plaintext_totp_seeds(session_factory, settings)

    # --- Guardian-phone backfill (audit SEC-08) ---
    _sweep_plaintext_phones(session_factory, settings)

    # --- AppContext ---
    ctx = AppContext(
        settings=settings,
        cache=cache,
        provider=provider,
        index=index,
        tutor=tutor,
        session_factory=session_factory,
        ai_job_tasks=set(),
        circuit_breaker=circuit_breaker,
        corpus_identity=corpus_record,
    )

    return ctx, provider, fast_provider, engine, session_factory
