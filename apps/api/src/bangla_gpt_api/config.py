from __future__ import annotations

import logging
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, cast, get_args, get_origin

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

PRODUCTION_ENVS = frozenset({"production", "prod", "staging"})
# BE/ENV-gate audit: PRODUCTION_ENVS is kept for reference, but it is no
# longer what is_production checks. The old allowlist ("these names ARE
# production") made safety a free-text spelling contest: boot a pilot with
# ENV=uat, ENV=live, or a typo like ENV=prodction and every guard silently
# switched off -- open /metrics, default JWT secret accepted, the mock
# provider serving fabricated answers to children, SMTP verification
# bypassed. The gate is now a DENYLIST of explicitly unguarded names:
# anything unknown boots guarded. staging keeps production parity by
# construction instead of by enumeration.
#
# These are the ONLY names that skip the guard, and each is a genuine
# development/CI lane: the test suite and dev loops, the developer's own
# machine, the CI container smoke, and Vercel preview builds. Anything
# else -- a deployment name, a typo -- runs the strict production boot
# battery and the denylist goes into the boot error so the operator can
# see which names WOULD have been unguarded. Pinned by tests/test_env_gate.py.
NON_PRODUCTION_ENVS = frozenset({"development", "dev", "local", "test", "ci", "preview"})
# staging/prod parity: staging runs the SAME strict boot guard and secret
# suppression as production (no default JWT_SECRET, no raw reset-token logs);
# only the data is non-authoritative. Enforced by tests/test_env_parity.py.
DEFAULT_JWT_SECRET = "dev-insecure-change-me"  # noqa: S105 - an obvious placeholder or a fixture name, not a credential


def _project_version() -> str:
    """Read the release version from ``apps/api/pyproject.toml``.

    The manifest is the repository's single source of truth (README: "Nothing
    else may carry a version number"); the installed distribution metadata is
    generated from it at install time.
    """
    manifest = Path(__file__).resolve().parents[2] / "pyproject.toml"
    with manifest.open("rb") as fh:
        return cast(str, tomllib.load(fh)["project"]["version"])


def _get_version() -> str:
    """Read version from the installed package metadata.

    Source-tree runs (bare execution, a harness with no installed
    distribution) fall back to the same pyproject.toml the metadata is built
    from, so the fallback tracks the release manifest instead of a literal
    that drifts on every version bump (F-053).
    """
    try:
        from importlib.metadata import version as _version

        return _version("bangla-gpt-api")
    except Exception:
        return _project_version()


class Settings(BaseSettings):
    """Single source of truth for every runtime parameter.

    ``.env.example`` must document every field here (enforced by
    ``tests/test_env_example.py``).
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def _treat_blank_envs_as_unset(cls, data: Any) -> Any:
        """Drop blank values for scalar-typed knobs so the default applies.

        docker-compose forwards documented knobs as ``VAR: ${VAR:-}``; an
        operator leaving the key out of ``.env`` hands the container the
        EMPTY STRING, and pydantic rejects ``""`` for bool/int/float fields
        with a raw ValidationError before any readable guard runs — the
        container crash-loops with no hint which knob was blank. compose
        semantics for ``${VAR:-}`` are "unset", so a blank (or
        whitespace-only) value is deleted here; anything non-blank still
        parses and still fails loudly on a real typo.
        """
        if not isinstance(data, dict):
            return data
        # Keys may arrive as env names ("PII_ALLOW_PLAINTEXT") or as field
        # names, depending on the source; both are case-insensitive matches
        # of the field name, so compare that way.
        scalar_types: dict[str, tuple[type, ...]] = {}
        for name, field in cls.model_fields.items():
            annotation = field.annotation
            if annotation is None:
                continue
            origin = get_origin(annotation)
            candidates = get_args(annotation) if origin is not None else (annotation,)
            scalars = tuple(t for t in candidates if t in (bool, int, float))
            if scalars:
                scalar_types[name.lower()] = scalars
        for key, value in list(data.items()):
            if not isinstance(value, str) or value.strip() != "":
                continue
            if str(key).lower() in scalar_types:
                del data[key]
        return data

    app_name: str = "Bangla GPT API"
    version: str = _get_version()
    env: str = "development"

    # --- AI providers ---
    # Primary provider: "mock", "gemini", or "openai"
    llm_provider: str = "mock"
    gemini_api_key: str | None = None
    # Verified live 2026-08-26 with new-format ("AQ.") API keys, which cannot
    # access legacy models like gemini-2.5-flash ("no longer available to new
    # users"). Override via GEMINI_MODEL if your account has broader access.
    gemini_model: str = "gemini-3.1-flash-lite"
    # model router: model serving SIMPLE routes. Empty -> the main
    # model serves every route (routes are still decided + logged).
    gemini_fast_model: str = ""
    # OpenAI-compatible provider settings
    openai_api_key: str | None = None
    # gpt-4o-mini shuts down 2027-01-14; gpt-6-luna is OpenAI's listed
    # replacement (deprecations page, verified 2026-12-18; see model_registry).
    openai_model: str = "gpt-6-luna"
    openai_base_url: str | None = None  # None -> official OpenAI endpoint
    # Fallback provider (secondary). E.g., "gemini" when primary is "openai".
    # Empty -> no fallback. When set and primary fails with ProviderError,
    # the fallback is used automatically (circuit breaker enabled).
    llm_fallback_provider: str = ""  # "gemini" | "openai" | ""
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    # A9: hard ceiling on generated completion size, wired into every real
    # provider payload (OpenAI max_tokens / Gemini maxOutputTokens). Bounds
    # the cost of a looping model; 0 disables the cap (key omitted).
    llm_max_output_tokens: int = 2048
    # AI-002: monthly per-user AI budget (USD, estimated — see services/costs.py).
    # 0 (default) = unlimited. When set, generation entry points refuse with
    # 429 ai_budget_exceeded once the user's current-month ledger hits the cap.
    ai_monthly_budget_usd_per_user: float = 0.0
    # F-031: operator kill switch for AI generation. false = the tutor/chat
    # generation surfaces answer with a localized refusal envelope
    # (refused_reason=ai_generation_disabled) instead of calling a provider;
    # retrieval, /search, the reader and quizzes keep working, and provider/
    # index construction is untouched (unlike unsetting LLM_PROVIDER, which
    # also removes the index). Default true keeps generation on.
    ai_generation_enabled: bool = True
    # RAG-27: retrieval-only degraded mode. When the provider cannot serve a
    # turn (ProviderError after its retries and circuit breaker) and this is
    # true, the tutoring surfaces answer with the retrieved textbook excerpts
    # and their citations -- an explicitly ungrounded response
    # (refused_reason=provider_unavailable) -- instead of the 502
    # llm_unavailable envelope. Default false keeps the pinned 502 contract;
    # enable it where an excerpt is more useful to a student than an error.
    retrieval_only_fallback_enabled: bool = False
    # Circuit breaker thresholds
    circuit_breaker_failure_threshold: int = 3  # failures before opening
    circuit_breaker_reset_timeout_seconds: float = 60.0  # seconds before half-open
    # PRIV-06: which vendor tier key this deployment runs on. The vendor's
    # free tier uses submitted content to improve its products, which must
    # not happen silently for children's questions (docs/playstore/
    # data-safety.md). The Literal makes a typo a loud boot failure instead
    # of a silently unguarded value.
    llm_data_use_tier: Literal["unset", "free", "paid"] = "unset"
    # PRIV-06: set true only after the tier's data-use/retention terms have
    # been looked up and recorded (with a date) per data-safety.md open item
    # 1. A production boot with LLM_DATA_USE_TIER=free refuses without it;
    # "unset" stays a deploy-time decision between this and the owner's
    # paid-tier confirmation.
    llm_data_use_acknowledged: bool = False

    # --- RAG v2 retrieval ---
    # "hybrid" = lexical BM25 lane + vector lane fused by reciprocal rank
    # fusion, then lexically reranked (retrieval/hybrid_index.py).
    # "bm25" = lexical lane only (v1 baseline).
    retrieval_mode: str = "hybrid"
    # Empty -> the deterministic local hash-ngram embedder serves the vector
    # lane. Naming a model turns the vector lane into a real remote
    # embedder, which additionally requires an endpoint + key below — a
    # model name without a backend is a configuration error (retrieval/
    # embedding.py::build_embedder), never a silent downgrade.
    embedding_model: str = ""
    # Remote embedding endpoint (POST {base}/embeddings, OpenAI-compatible).
    # Switching EMBEDDING_MODEL invalidates every previously produced
    # vector — bump the corpus version alongside the model.
    embedding_api_base: str = "https://api.openai.com/v1"
    embedding_api_key: str = ""
    # RAG V5 (W2): "local" keeps the deterministic HashingEmbedder default;
    # "neural" selects the benchmark-gated local neural adapter (never a
    # hidden fallback — V5 §8). Non-default until the model-selection gate
    # passes on human-reviewed Class 6 labels.
    embedding_provider: str = "local"
    embedding_model_revision: str = ""
    # Exact output dimension of the selected neural model (identity field;
    # the manifest gate refuses a mismatch).
    embedding_dimension: int = 0
    # RAG V5 (W7): off = today's behavior; shadow = deterministic verdicts
    # attached as an additive field, never blocking; enforce = blocking,
    # refused at boot unless explicitly approved (no calibrated verifier
    # exists yet, so production must not reach it by accident).
    evidence_verification_mode: str = "off"  # off | shadow | enforce
    evidence_verification_enforce_approved: bool = False
    # Retrieval-shape knobs (audit F-05/D1). The defaults ARE the measured
    # values the grounding/rerank work shipped with; overrides exist for
    # offline benchmark sweeps against the committed eval baselines, not for
    # live hot-guessing. Changing any of these moves the grounding gate and
    # the ranking — re-run the golden eval before production.
    rag_top_k: int = 3
    rag_min_coverage: float = 0.5
    rag_rrf_k: int = 60
    rag_candidate_factor: int = 3
    rag_w_rrf: float = 1.0
    rag_w_coverage: float = 0.5
    rag_w_proximity: float = 0.8
    rag_w_trigram: float = 0.3
    rag_proximity_window: int = 40
    # Retrieval engine v2, rerank stage (retrieval/reranker.py): "lexical"
    # keeps the deterministic ranker (the served default); "cross_encoder"
    # decorates it with an endpoint-driven reranker (TEI/Cohere-shaped
    # POST {endpoint}/rerank) and degrades to the lexical ordering on any
    # failure. An endpoint without a model (or either without the other)
    # is a configuration error, never a silent downgrade.
    # Dense-lane backend (retrieval/pgvector_lane.py): "memory" keeps the
    # in-memory VectorIndex (the served default, rebuilt per worker at
    # boot); "pgvector" serves exact-cosine hits from the ACTIVE index
    # generation in PostgreSQL. pgvector mode refuses to boot without a
    # PostgreSQL URL and an activated generation matching the configured
    # embedder — there is no silent fallback to the memory lane.
    rag_vector_backend: str = "memory"  # memory | pgvector
    rag_reranker: str = "lexical"
    rag_reranker_endpoint: str = ""
    rag_reranker_model: str = ""
    rag_reranker_api_key: str = ""
    rag_reranker_timeout_seconds: float = 1.5
    rag_w_cross_encoder: float = 1.0
    rag_cross_encoder_base_weight: float = 0.15
    # Retrieval engine v2, expansion stage (retrieval/expansion.py): OFF by
    # default. When true, the selected top evidence gains its same-section,
    # same-class neighbors (RAG_NEIGHBOR_PER_SIDE each side) before the
    # grounding gate reads them — the evidence budget and the gate
    # thresholds are unchanged, and the eval battery measures the effect.
    rag_neighbor_expansion: bool = False
    rag_neighbor_per_side: int = 1

    # --- persistence ---
    # File-based SQLite by default so local dev data survives restarts.
    # In-memory ("sqlite://" / "sqlite:///:memory:") is for tests only;
    # production boot refuses in-memory stores (see enforce_production_safety).
    database_url: str = "sqlite:///./bangla_gpt.db"

    # --- auth ---
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_expire_minutes: int = 60
    # SEC-09: a session's absolute lifetime, anchored at the initial
    # password authentication (`auth_time` claim, preserved across
    # renewals). Renewal slides the 60-minute expiry but can never extend
    # a session past this cap; re-login is required afterwards.
    session_absolute_hours: int = 24
    # SEC-03: bulk data export requires recent password authentication
    # (`auth_time` within this window), mirroring erasure's password
    # requirement — a stolen bearer token alone must not exfiltrate a
    # child's complete record.
    export_fresh_auth_minutes: int = 10
    # SEC-03: tokens are stamped with and verified against these so a token
    # minted for a different audience/issuer (e.g. a future service sharing the
    # signing key) cannot be replayed here.
    jwt_issuer: str = "bangla-gpt-api"
    jwt_audience: str = "bangla-gpt-clients"
    password_reset_token_minutes: int = 30
    # SEC-02: the length floor of the documented password policy (NIST
    # SP 800-63B-4 s3.1.1.2; see auth/security.py for the full citation).
    # 8 is the product's documented contract and the figure the policy allows
    # for a password used only as one factor of MFA; the policy requires 15
    # for single-factor passwords, so an operator running without mandatory
    # MFA raises this to 15. Length is the ONLY structural rule -- no
    # composition requirements, and passphrases up to PASSWORD_MAX_LENGTH
    # (128) are accepted.
    password_min_length: int = 8
    # SEC-02/F-143: what POST /auth/register answers for an address that is
    # already registered. "disclose" (default) keeps the documented 409
    # email_taken: signup gets an immediate, actionable answer, and a
    # stranger's retry cannot appear to succeed on an existing account. It
    # is also an unauthenticated enumeration oracle the sibling credential
    # routes do not have. "generic" answers 202 {"status": "accepted"} for
    # both a new and a taken address, closing the oracle at the cost of a
    # registration that creates nothing and says so only in the log; that
    # mode expects an SMTP-backed, API-first deployment (the auto-login
    # 201 body is only produced under "disclose"). Owner decision:
    # docs/security/threat-model.md records both postures and the trade.
    registration_email_conflict: Literal["disclose", "generic"] = "disclose"

    # --- admin bootstrap / lifecycle ---
    admin_email: str | None = None
    admin_password: str | None = None
    force_admin_password_change: bool = True

    # --- HTTP hardening ---
    allowed_origins: str = ""
    # Ceiling must fit the wave-2 vision contract (up to 1_500_000 decoded
    # bytes of base64 in one chat turn); a smaller limit makes the middleware
    # reject a valid image turn before the route can answer image_invalid.
    max_body_bytes: int = 4_000_000

    # --- rate limiting ---
    rate_limit_login_per_minute: int = 10
    rate_limit_tutor_per_minute: int = 30
    # Generic IP ceiling for remaining /tutor/* routes (conversation listing).
    rate_limit_tutor_ip_per_minute: int = 60
    rate_limit_backend: str = "memory"  # memory | redis
    rate_limit_fail_open: bool = False
    redis_url: str | None = None
    # inline = scheduler loops inside the web process (default);
    # arq = an external ARQ worker owns the schedule (job bodies live in jobs.py).
    jobs_backend: str = "inline"  # inline | arq
    # Enable ONLY behind a trusted reverse proxy (Caddy/nginx) that APPENDS
    # the real peer to X-Forwarded-For ($proxy_add_x_forwarded_for) and is the
    # only trusted hop; the limiter reads the LAST valid entry (S-001). With
    # any other proxy setup the header is spoofable and clients could rotate
    # fake rate-limit identities.
    trust_proxy_headers: bool = False
    # Fernet key (PII_ENC_KEY) for encrypting guardian phone at rest.
    # Production boot refuses to start without a valid key (enforce_production_safety).
    pii_enc_key: str | None = None
    # B-04: the old behaviour passed guardian phones through unencrypted
    # whenever no key was configured -- silently, everywhere. Dev/test keep
    # that convenience, but only because this flag names the choice;
    # production refuses to boot with it on, and with it off a missing key
    # makes the write fail with a coded 503 instead of storing PII in the
    # clear (security.py::encrypt_pii_strict).
    pii_allow_plaintext: bool = True

    # --- chat ---
    chat_history_messages: int = 8
    # A24: per-message cap applied when conversation history is replayed
    # into a prompt, so one giant pasted turn cannot blow the context.
    chat_history_message_char_limit: int = 2000
    # D3 (upgrade plan): token ceiling on the PROMPT COPY of conversation
    # history. The count cap above and the per-message char cap stay
    # untouched, and retrieval always sees the full capped history; only
    # what reaches the prompt is pruned (newest contiguous suffix first).
    # Counted with the Bangla-block-aware tokenizer
    # (retrieval.hybrid.tokenize) -- a LOCAL ESTIMATE, not a provider
    # window guarantee. Default is (8 x 2000) / 4: the chars/4 reading of
    # the largest history the existing caps can produce, so ordinary
    # traffic is byte-identical and only spacing-inflated histories bind.
    # Non-positive values fail at startup; they must never silently
    # disable pruning.
    chat_history_token_budget: int = Field(default=4000, gt=0)
    chat_retention_days: int = 180

    # Product analytics trail (analytics_events). The model docstring claims
    # "cleaned by the retention sweep" and no sweep touched the table at all,
    # so the trail grew without bound and survived account erasure still
    # carrying user_id (F-058). Same window as chat by default; the trail is
    # coarser data than the conversation itself.
    analytics_retention_days: int = 180
    # DB-04: the answer log is the child's graded-answer record — it gets a
    # LONG window (two school years) but it GETS one now; the table shipped
    # without a timestamp at all, so nothing could ever age it out.
    answer_log_retention_days: int = 730
    # The AI spend ledger. The budget math only reads the current month, so
    # a year of history is generous for dashboards and audits while keeping
    # the table bounded for accounts that live for years.
    ai_usage_retention_days: int = 365
    # F-007: ai_jobs rows were only ever removed by account erasure, so the
    # payload/result JSON of every finished job accumulated forever. Thirty
    # days covers a teacher's own review window and any incident review that
    # starts promptly; in-flight rows are never swept.
    ai_jobs_retention_days: int = 30

    # --- AI job lifecycle (F-007) ---
    # Total runner executions for one job, at least 1. Transient provider
    # failures (ProviderError / transport errors) get the remaining attempts
    # with exponential backoff; caller-fixable failures (bad payload, unknown
    # kind) fail on the first attempt -- see jobs.ai_job_retry_plan.
    ai_job_max_attempts: int = 3
    # First backoff delay in seconds; doubles per attempt, capped at 4 s (the
    # provider chain's own ceiling), so a bounded retry chain stays inside
    # the same order of magnitude as one provider call.
    ai_job_retry_backoff_seconds: float = 0.5
    # How long an Idempotency-Key stays replayable on POST /teacher/jobs. A
    # repeat inside the window returns the SAME job (one provider call); a
    # repeat after it is a new request.
    ai_job_idempotency_window_minutes: int = 1440

    # --- parent invites ---
    invite_ttl_minutes: int = 1440
    # Legacy bare-ID parent linking is DISABLED by default: any parent could
    # link any student_id and read progress. The invite-code flow replaces it;
    # enable only for controlled migrations/tests.
    allow_direct_parent_link: bool = False

    # --- email delivery (password reset) ---
    smtp_enabled: bool = False
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    # ANON-06: true (default) requires the relay to speak STARTTLS -- reset and
    # verification codes must not cross the wire in cleartext. False is for a
    # local sink without TLS (mailpit on 1025, the documented test container):
    # the mailer then upgrades opportunistically when the relay advertises it.
    smtp_require_starttls: bool = True

    # --- parent weekly digest ---
    # Sunday ~22:00 Dhaka, once per ISO week; summary aggregates only, never
    # conversation content. Check cadence for the in-process scheduler loop.
    parent_digest_enabled: bool = True
    parent_digest_check_minutes: int = 60

    # --- nightly weakness reconciliation ---
    # Daily 03:00 Dhaka: recompute chapter-root ConceptMastery from the graded
    # answer log (aggregate counts only, ). Keeps the persisted per-concept
    # mastery in sync with the rollup that Home/Teacher/Parent read.
    weakness_refresh_enabled: bool = True
    weakness_refresh_check_minutes: int = 60

    # --- data ---
    nctb_corpus_dir: str | None = None
    # F-016: with NCTB_CORPUS_DIR empty (the compose default) the tutor falls
    # back to the bundled 78-chunk synthetic sample corpus and cites it as
    # evidence. That fallback is a legitimate start-small mode, so it gets an
    # explicit opt-in instead of being deleted; a production boot with a
    # billable provider and no corpus is refused without it
    # (see _validate_corpus in main.py and the load-time guard in
    # initialize/dependencies.py).
    allow_bundled_sample_corpus_in_production: bool = False

    # --- default rate limit rules (merged over per-field settings in middleware_stack) ---
    # NOTE: the chat LLM routes are /tutor/conversations/{id}/messages[/stream];
    # a "/tutor/chat" key would match no real path.
    rate_limit_rules: dict[str, tuple[int, str]] = {
        "/auth/login": (10, "ip"),
        "/auth/mfa/challenge": (5, "ip"),
        # F-076: registration was unlimited -- each call runs Argon2id and
        # sends a verification mail, so an unbounded caller was an unbounded
        # CPU and mail pump from one address.
        "/auth/register": (10, "ip"),
        # The authenticated MFA legs (enroll/verify/disable). Scoped per user,
        # not per IP, because a school NAT puts a whole class behind one
        # address; the genuine brute-force surface is /auth/mfa/challenge
        # above, which stays the tighter 5/minute bound.
        "/auth/mfa": (20, "user"),
        "/tutor/ask": (30, "user"),
        "/tutor/conversations": (30, "user"),
        "/tutor": (60, "ip"),
        # B-02: session renewal. User-scoped: a school NAT shares one IP
        # across a class, and the proactive renewal loop fires on every api()
        # call near the token's last five minutes -- a per-IP bound would
        # throttle a whole classroom's honest sessions at once.
        "/auth/renew": (60, "user"),
        "/auth/forgot": (10, "ip"),
        "/auth/reset": (10, "ip"),
        # The password-verifying counterpart of /auth/login had NO rule: a
        # stolen-token holder (or shared school device) could guess the
        # CURRENT password unbounded, and each attempt costs two Argon2id
        # operations (verify + hash-on-save) -- the worst cost profile on any
        # credential endpoint, with no throttle. Scoped per user for the same
        # school-NAT reason as /auth/mfa above; the unauthenticated fallback
        # is the caller's IP.
        "/auth/change-password": (10, "user"),
        # Unauthenticated resend (login stuck at email_unverified) must be
        # throttled like forgot/reset to avoid email-spam abuse.
        "/auth/resend-verification": (10, "ip"),
        "/auth/verify-email": (10, "ip"),
        # F-147: /auth/join-school is unauthenticated, redeems a staff
        # invite code and CREATES a staff account on success, so an
        # unthrottled caller had a free guessing oracle (and a free
        # account-creation pump) from one address.
        "/auth/join-school": (10, "ip"),
        # The invite code is 64 bits, but an unthrottled redeem is still a free
        # oracle for guessing one.
        "/parents/link/invite": (10, "ip"),
        # F-127: /users was never rated. DELETE /users/me performs an
        # Argon2id current-password check (a guessing oracle for a stolen
        # token), the sessions-revoke endpoint is destructive, and GET
        # /users/me is on the hot path -- a per-user bound covers all three
        # (school NATs share one IP, so user scope is the correct key).
        "/users/me": (10, "user"),
        # F-148: the export materialises every conversation/message/attempt
        # of one account; the tighter rule is deliberate and below the
        # /users/me bound that also matches this path.
        "/users/me/export": (5, "user"),
        # Platform-wide rebuild of the aggregate report; admin-only but not
        # free (full-table aggregates).
        "/admin/reports": (10, "user"),
        # F-140: the retention sweep is destructive and irreversible, so it
        # is confirmation-gated (see routers/admin.py) AND bounded -- a
        # confirmed caller must not be able to loop it at full speed.
        "/admin/maintenance": (5, "user"),
        # The costly teacher AI paths: each spends provider tokens on a
        # teacher's behalf, so without a per-user bound one token can loop at
        # full network speed and the bill lands on the account (SEC-002).
        "/teacher/content": (20, "user"),
        "/teacher/qpapers": (20, "user"),
        "/teacher/lesson-plans": (20, "user"),
        "/teacher/generate": (20, "user"),
        "/teacher/jobs": (20, "user"),
        # Roster import runs one Argon2id hash per created student.
        "/teacher/classrooms": (30, "user"),
        # S-003: each of these opens one QuizAttempt (plus an in-app
        # notification) per roster student in a single call, so an unbounded
        # caller is an unbounded row/notification pump aimed at minors.
        "/teacher/shorttests": (20, "user"),
        "/teacher/assignments": (20, "user"),
        # S-012: quiz generation walks the whole corpus and inserts a
        # QuizAttempt per call; unbounded it is both CPU and storage abuse.
        # Per user, not per IP: a school NAT must not lock out a classroom.
        "/quizzes": (20, "user"),
        "/events": (60, "ip"),
    }

    # --- observability ---
    log_level: str = "INFO"
    sentry_dsn: str | None = None
    sentry_env: str = "development"
    # Sentry transaction sample rate (0-1). Was hardcoded 0.1 at the
    # sentry_sdk.init site (initialize/observability.py); error capture is
    # unaffected -- this tunes only performance-transaction sampling. Values
    # outside [0, 1] are clamped there.
    sentry_traces_sample_rate: float = 0.1

    # --- hardening (Phase 4) ---
    # protect /metrics in production — internal ingress or bearer token
    metrics_require_auth: bool = False
    metrics_token: str | None = None
    # Postgres statement_timeout (ms), applied per connection in
    # db/session.py: one runaway statement must not hold a pooled connection
    # indefinitely on the single-host deployment. 0 disables it (e.g. for
    # migration-style long DDL on a dedicated connection). SQLite
    # (dev/CI/live) is unaffected.
    postgres_statement_timeout_ms: int = 30000
    # The arq worker serves no HTTP; WORKER_METRICS_PORT > 0 starts a
    # prometheus_client HTTP server on that port so scheduled-job outcomes
    # (bgpt_worker_jobs_total) are scrapable. 0 keeps the historical
    # behaviour (no metrics endpoint); the compose worker profile sets 9101.
    # Security posture (2026-11-18 audit): the endpoint is deliberately
    # unauthenticated, unlike the API's token-gated /metrics — it exposes
    # job counters and durations only (no request data, no PII), binds
    # inside the container, and compose publishes no host port, so its
    # reach is the compose network. If a deployment ever publishes it, gate
    # it the way routers/system.py gates /metrics before exposing.
    worker_metrics_port: int = 0

    @property
    def is_production(self) -> bool:
        # Denylist, not allowlist: see NON_PRODUCTION_ENVS at the top of
        # this file. The frozenset is inlined here on purpose -- this is the
        # one decision every guard reads, and it must not depend on a
        # module-global lookup resolving at call time. Keep the two in sync
        # (tests/test_env_gate.py pins the behaviour on both ends).
        return self.env.strip().lower() not in frozenset(
            {"development", "dev", "local", "test", "ci", "preview"}
        )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def has_billable_llm_provider(self) -> bool:
        """True when a configured provider bills per token (not the mock).

        Used by the production boot guards (F-016 corpus, F-034 AI budget):
        the mock provider is itself refused in production unless the offline
        demo opt-in is set, and its ledger cost is exactly 0, so there is no
        spend ceiling to enforce and no real answer served from a sample
        corpus. A named fallback provider counts too -- it can serve traffic.
        """
        return any(
            name.strip().lower() not in ("", "mock")
            for name in (self.llm_provider, self.llm_fallback_provider)
        )


def gunicorn_worker_count(raw: str | None = None) -> int:
    """Worker count gunicorn would start (mirrors the container CMD).

    Fails safe: anything that is not a positive integer -- unset, empty,
    unparseable, zero or negative -- is reported as the container default
    of 2. Clamping to 1 instead would silently switch the SQLite,
    rate-limit and hot-reindex guards OFF, which is the opposite of what
    an invalid value should do. `raw` overrides the environment (tests).
    """
    import os

    value = os.environ.get("WEB_CONCURRENCY", "") if raw is None else raw
    try:
        count = int(value.strip())
    except (ValueError, AttributeError):
        return 2
    return count if count >= 1 else 2


@lru_cache
def get_settings() -> Settings:
    return Settings()
