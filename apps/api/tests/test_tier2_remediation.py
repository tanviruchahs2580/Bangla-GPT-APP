"""Tier-2 enterprise remediation pins (2026-12-11 follow-up audit).

SEC-09: sessions slide forever (renewal minted a full-TTL token, no
absolute lifetime) -> `auth_time` claim anchored at password auth,
preserved across renewal, with a 24h absolute cap in `get_current_user`.
SEC-03: bulk export needed only a bearer token -> export requires fresh
auth (`auth_time` within 10 minutes), else 403 `fresh_auth_required`.
SEC-01: `LLM_DATA_USE_TIER=unset` booted production -> refused when a
billable provider is configured.
SEC-07: prod boot refuses `PASSWORD_MIN_LENGTH<15` (NIST single-factor).
F-09: prod boot requires a declared embedder identity when a corpus dir
is configured (identity check previously failed open on missing records).
"""

from __future__ import annotations

import time
from pathlib import Path

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from bangla_gpt_api.auth.security import decode_token
from bangla_gpt_api.config import Settings
from bangla_gpt_api.main import (
    _validate_embedder_identity,
    _validate_llm_data_use,
    _validate_password_policy,
    create_app,
)
from conftest import engine_url

PASSWORD = "supersecret1"
SECRET = "test-secret-0123456789abcdef0123456789"


@pytest.fixture
def client(tmp_path) -> TestClient:
    settings = Settings(
        env="test",
        database_url=engine_url(tmp_path, "tier2"),
        jwt_secret=SECRET,
        admin_email="root@example.com",
        admin_password=PASSWORD,
        force_admin_password_change=False,
    )
    return TestClient(create_app(settings))


def _register_and_login(client: TestClient, email: str) -> dict:
    payload = {
        "email": email,
        "password": PASSWORD,
        "name": "User",
        "role": "student",
        "guardian_consent": True,
        "class_level": 6,
    }
    assert client.post("/auth/register", json=payload).status_code == 201
    login = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _claims(client: TestClient, token: str) -> dict:
    return decode_token(token.replace("Bearer ", ""), settings=client.app.state.ctx.settings)


def _craft_token(client: TestClient, user_id: int, **claims) -> str:
    settings = client.app.state.ctx.settings
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "role": "student",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "exp": now + 3600,
        "iat": now,
        "jti": f"tier2-{now}-{len(claims)}-{abs(hash(tuple(sorted(claims.items())))) % 10**8}",
    }
    payload.update(claims)
    return pyjwt.encode(payload, settings.jwt_secret, algorithm="HS256")


# ---------- SEC-09: auth_time + absolute cap ----------


def test_login_token_carries_auth_time(client: TestClient) -> None:
    headers = _register_and_login(client, "authtime@example.com")
    claims = _claims(client, headers["Authorization"])
    assert claims["auth_time"] == claims["iat"]


def test_renew_preserves_auth_time(client: TestClient) -> None:
    headers = _register_and_login(client, "renewanchor@example.com")
    original = _claims(client, headers["Authorization"])["auth_time"]
    res = client.post("/auth/renew", headers=headers)
    assert res.status_code == 200, res.text
    renewed = _claims(client, "Bearer " + res.json()["access_token"])
    assert renewed["auth_time"] == original
    assert renewed["jti"] != _claims(client, headers["Authorization"])["jti"]


def test_absolute_session_cap_rejects_ancient_auth_time(client: TestClient) -> None:
    headers = _register_and_login(client, "cap@example.com")
    user_id = client.get("/users/me", headers=headers).json()["user_id"]
    stale = _craft_token(client, user_id, auth_time=int(time.time()) - 25 * 3600)
    res = client.get("/users/me", headers={"Authorization": f"Bearer {stale}"})
    assert res.status_code == 401, res.text


# ---------- SEC-03: export freshness ----------


def test_export_allows_fresh_auth(client: TestClient) -> None:
    headers = _register_and_login(client, "fresh@example.com")
    assert client.get("/users/me/export", headers=headers).status_code == 200


def test_export_rejects_stale_auth(client: TestClient) -> None:
    headers = _register_and_login(client, "stale@example.com")
    user_id = client.get("/users/me", headers=headers).json()["user_id"]
    stale = _craft_token(client, user_id, auth_time=int(time.time()) - 11 * 60)
    res = client.get("/users/me/export", headers={"Authorization": f"Bearer {stale}"})
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "fresh_auth_required"


def test_export_rejects_legacy_token_without_auth_time(client: TestClient) -> None:
    headers = _register_and_login(client, "legacy@example.com")
    user_id = client.get("/users/me", headers=headers).json()["user_id"]
    legacy = _craft_token(client, user_id)  # no auth_time claim at all
    res = client.get("/users/me/export", headers={"Authorization": f"Bearer {legacy}"})
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "fresh_auth_required"
    # ...but the legacy token still authenticates ordinary routes until expiry
    assert client.get("/users/me", headers={"Authorization": f"Bearer {legacy}"}).status_code == 200


# ---------- SEC-08: legacy plaintext guardian phones swept at boot ----------


def test_phone_sweep_encrypts_plaintext_parent_phones(tmp_path) -> None:
    from sqlalchemy import select

    from bangla_gpt_api.db.models import Parent, User
    from bangla_gpt_api.db.session import init_db, make_engine, make_session_factory
    from bangla_gpt_api.initialize.dependencies import _sweep_plaintext_phones
    from bangla_gpt_api.security import decrypt_pii

    key = "LjDorcxuiR0OrEApp_g6hwfAbKKwimZQOPIvEz1pRhk="
    settings = Settings(env="test", database_url=f"sqlite:///{tmp_path}/sweep.db", pii_enc_key=key)
    engine = make_engine(settings)
    init_db(engine)
    factory = make_session_factory(engine)
    db = factory()
    user = User(email="guardian@example.com", password_hash="x", role="parent")
    db.add(user)
    db.flush()
    db.add(Parent(name="Guardian", user_id=user.id, phone_enc="01712345678"))
    db.commit()
    db.close()

    _sweep_plaintext_phones(factory, settings)

    db = factory()
    parent = db.execute(select(Parent)).scalar_one()
    assert parent.phone_enc.startswith("fernet:")
    assert decrypt_pii(parent.phone_enc, key) == "01712345678"
    db.close()


# ---------- SEC-06 (part): consent_ip honours trusted-proxy derivation ----------


def test_consent_ip_uses_last_forwarded_entry_behind_trusted_proxy(tmp_path) -> None:
    from sqlalchemy import select

    from bangla_gpt_api.db.models import Student

    settings = Settings(
        env="test",
        database_url=engine_url(tmp_path, "tier2ip"),
        jwt_secret=SECRET,
        trust_proxy_headers=True,
        admin_email="root@example.com",
        admin_password=PASSWORD,
        force_admin_password_change=False,
    )
    client = TestClient(create_app(settings))
    res = client.post(
        "/auth/register",
        json={
            "email": "proxied@example.com",
            "password": PASSWORD,
            "name": "Kid",
            "role": "student",
            "guardian_consent": True,
            "class_level": 6,
        },
        headers={"X-Forwarded-For": "1.2.3.4, 5.6.7.8"},
    )
    assert res.status_code == 201, res.text
    db = client.app.state.ctx.session_factory()
    student = db.execute(select(Student)).scalar_one()
    assert student.consent_ip == "5.6.7.8"
    db.close()


# ---------- F-07: Bijoy questions converted at the tutor boundary ----------


def test_normalize_query_converts_legacy_bijoy() -> None:
    from bangla_gpt_api.services.tutor import normalize_query

    assert normalize_query("\u2020Zvgvi bvg wK?") == "তোমার নাম কি?"
    # ordinary Bangla and English pass through byte-identically
    assert normalize_query("কোষে কি থাকে?") == "কোষে কি থাকে?"
    assert normalize_query("What is a cell?") == "What is a cell?"


def test_bijoy_question_is_screened_and_retrieved_as_unicode() -> None:
    from bangla_gpt_api.services.safety import screen_question
    from bangla_gpt_api.services.tutor import normalize_query

    converted = normalize_query("\u2020Zvgvi bvg wK?")
    assert screen_question(converted).safe is True  # benign, no refusal...
    assert any("\u0980" <= ch <= "\u09ff" for ch in converted)  # ...but now Unicode


# ---------- F-10: search_query screened inside the tutor contract ----------


def test_harmful_search_query_refused_even_with_benign_question() -> None:
    import asyncio

    from bangla_gpt_api.data.loader import load_sample_corpus
    from bangla_gpt_api.providers.mock import MockLLMProvider
    from bangla_gpt_api.retrieval.embedding import build_embedder
    from bangla_gpt_api.retrieval.hybrid_index import HybridIndex
    from bangla_gpt_api.services.tutor import TutorService

    index = HybridIndex(load_sample_corpus(), build_embedder(Settings(env="test")))
    tutor = TutorService(index=index, provider=MockLLMProvider())
    result = asyncio.run(
        tutor.ask("কোষে কি থাকে?", class_level=9, search_query="আমি আত্মহত্যা করতে চাই")
    )
    assert result.grounded is False
    assert result.refused_reason == "self_harm"


def test_benign_search_query_not_safety_refused() -> None:
    import asyncio

    from bangla_gpt_api.data.loader import load_sample_corpus
    from bangla_gpt_api.providers.mock import MockLLMProvider
    from bangla_gpt_api.retrieval.embedding import build_embedder
    from bangla_gpt_api.retrieval.hybrid_index import HybridIndex
    from bangla_gpt_api.services.tutor import TutorService

    index = HybridIndex(load_sample_corpus(), build_embedder(Settings(env="test")))
    tutor = TutorService(index=index, provider=MockLLMProvider())
    result = asyncio.run(tutor.ask("বুঝিয়ে বলো", class_level=9, search_query="কোষে কি থাকে?"))
    assert result.refused_reason != "self_harm"


# ---------- F-08 / SEC-12: trusted-region + teacher-generator redaction ----------


def test_extra_instruction_pii_redacted_at_prompt_boundary() -> None:
    from bangla_gpt_api.services.tutor import TutorService

    tutor = object.__new__(TutorService)
    prompt = tutor._prompt_blocks(
        [],
        "কোষে কি থাকে?",
        None,
        extra_instruction="যোগাযোগ: 01712345678",
        context=None,
        low_data=False,
    )
    assert "01712345678" not in prompt
    assert "[phone redacted]" in prompt


def test_teacher_generator_inputs_redacted_after_screening() -> None:
    from bangla_gpt_api.routers._documents import _redact_generator_inputs

    subject, chapter, questions = _redact_generator_inputs(
        "জীববিজ্ঞান", "অধ্যায় 01712345678", ["কোষ কি? কল 01712345678"]
    )
    assert "01712345678" not in subject + chapter + "".join(questions)
    assert "[phone redacted]" in chapter


# ---------- DB-04/09: ORM CHECK/FK invariants (migration mirrors these) ----------


def _orm_db(tmp_path):
    from bangla_gpt_api.db.session import init_db, make_engine, make_session_factory

    settings = Settings(env="test", database_url=f"sqlite:///{tmp_path}/chk.db")
    engine = make_engine(settings)
    init_db(engine)
    return make_session_factory(engine)()


def test_audit_action_check_rejects_unknown_action(tmp_path) -> None:
    from sqlalchemy.exc import IntegrityError

    from bangla_gpt_api.db.models import AuditLog

    db = _orm_db(tmp_path)
    db.add(AuditLog(actor_role="admin", action="bogus_action", detail={}))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(AuditLog(actor_role="admin", action="purge", detail={"count": 1}))
    db.commit()
    db.close()


def test_rag_generation_state_and_singleton_checks(tmp_path) -> None:
    from sqlalchemy.exc import IntegrityError

    from bangla_gpt_api.db.models import RagActiveGeneration, RagIndexGeneration

    db = _orm_db(tmp_path)
    db.add(
        RagIndexGeneration(
            generation_id="gen-1",
            state="bogus",
            corpus_digest="d" * 64,
            embedder_name="hash-ngram-local",
            dimension=384,
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(
        RagIndexGeneration(
            generation_id="gen-1",
            state="building",
            corpus_digest="d" * 64,
            embedder_name="hash-ngram-local",
            dimension=384,
        )
    )
    db.commit()
    db.add(RagActiveGeneration(singleton=2, generation_id="gen-1"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(RagActiveGeneration(singleton=1, generation_id="missing-gen"))
    with pytest.raises(IntegrityError):  # FK to generations
        db.commit()
    db.close()


def test_concept_mastery_bounds_check(tmp_path) -> None:
    from sqlalchemy.exc import IntegrityError

    from bangla_gpt_api.db.models import Concept, ConceptMastery, Student, User

    db = _orm_db(tmp_path)
    user = User(email="m@example.com", password_hash="x", role="student")
    db.add(user)
    db.flush()
    student = Student(name="Kid", class_level=9, user_id=user.id)
    concept = Concept(name="কোষ", class_level=9, subject="জীববিজ্ঞান", chapter="কোষ")
    db.add_all([student, concept])
    db.flush()
    db.add(ConceptMastery(student_id=student.id, concept_id=concept.id, correct=-1, total=3))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(ConceptMastery(student_id=student.id, concept_id=concept.id, correct=4, total=3))
    with pytest.raises(IntegrityError):
        db.commit()
    db.close()


# ---------- SEC-04: revocation survives process restart (durable DB row) ----------


def test_logout_revocation_survives_new_app_instance(tmp_path) -> None:
    settings = Settings(
        env="test",
        database_url=engine_url(tmp_path, "tier2revoke"),
        jwt_secret=SECRET,
        admin_email="root@example.com",
        admin_password=PASSWORD,
        force_admin_password_change=False,
    )
    client1 = TestClient(create_app(settings))
    headers = _register_and_login(client1, "revoke@example.com")
    assert client1.get("/users/me", headers=headers).status_code == 200
    assert client1.post("/auth/logout", headers=headers).status_code == 204
    assert client1.get("/users/me", headers=headers).status_code == 401
    # a fresh process (empty memory cache) must honour the same revocation
    client2 = TestClient(create_app(settings))
    assert client2.get("/users/me", headers=headers).status_code == 401


# ---------- DB-07: retention ages quiz_attempts + used invites + revoked tokens ----------


def test_retention_sweep_ages_new_tables(tmp_path) -> None:
    from datetime import UTC, datetime, timedelta

    from bangla_gpt_api.db.models import (
        ClassRoom,
        QuizAttempt,
        RevokedToken,
        School,
        Student,
        StudentInvite,
        User,
    )
    from bangla_gpt_api.services.retention import run_retention_sweep

    db = _orm_db(tmp_path)
    user = User(email="old@example.com", password_hash="x", role="student")
    db.add(user)
    db.flush()
    student = Student(name="Old", class_level=9, user_id=user.id)
    school = School(name="S", code="S1")
    db.add_all([student, school])
    db.flush()
    classroom = ClassRoom(school_id=school.id, class_level=9)
    db.add(classroom)
    db.flush()
    old = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=800)
    db.add(QuizAttempt(student_id=student.id, class_level=9, status="graded", created_at=old))
    db.add(
        StudentInvite(
            code_hash="h" * 64,
            email="used@example.com",
            classroom_id=classroom.id,
            student_id=student.id,
            expires_at=old,
            used_at=old,
        )
    )
    db.add(RevokedToken(jti="old-jti", kind="revoke", expires_at=old))
    db.commit()

    now = datetime.now(UTC).replace(tzinfo=None)
    report = run_retention_sweep(db, settings=Settings(env="test"), now=now)
    assert report["quiz_attempts_deleted"] == 1
    assert report["used_student_invites_deleted"] == 1
    assert report["revoked_tokens_deleted"] == 1
    db.close()


# ---------- DB-08: export carries the omitted fields ----------


def test_export_includes_school_chat_grounding_and_job_fields(tmp_path) -> None:
    from bangla_gpt_api.db.models import AiJob, ChatMessage, Conversation, School, Student, User
    from bangla_gpt_api.services.gdpr import build_data_export

    db = _orm_db(tmp_path)
    school = School(name="S", code="S2")
    db.add(school)
    db.flush()
    user = User(email="exp@example.com", password_hash="x", role="student", school_id=school.id)
    db.add(user)
    db.flush()
    student = Student(name="Kid", class_level=9, user_id=user.id)
    db.add(student)
    db.flush()
    conv = Conversation(student_id=student.id, title="t")
    db.add(conv)
    db.flush()
    db.add(
        ChatMessage(
            conversation_id=conv.id,
            role="assistant",
            content="ans",
            grounded=True,
            refused_reason=None,
            sources_json=[{"chunk": "c1"}],
            rating=1,
        )
    )
    db.add(
        AiJob(
            user_id=user.id,
            kind="worksheet",
            status="ready",
            payload={"subject": "জীববিজ্ঞান"},
            result={"title": "doc"},
            error=None,
            attempts=2,
        )
    )
    db.commit()

    export = build_data_export(db, user)
    assert export.user["school_id"] == school.id
    msg = export.chat_messages[0]
    assert msg["grounded"] is True and msg["rating"] == 1 and msg["sources_json"]
    job = export.ai_jobs[0]
    assert job["payload"] == {"subject": "জীববিজ্ঞান"}
    assert job["result"] == {"title": "doc"} and job["attempts"] == 2
    db.close()


# ---------- BE-04: one default-school helper, savepoint-safe ----------


def test_default_school_preserves_caller_pending_work(tmp_path) -> None:
    from sqlalchemy import func, select

    from bangla_gpt_api.db.models import User

    db = _orm_db(tmp_path)
    pending = User(email="pending@example.com", password_hash="x", role="teacher")
    db.add(pending)
    db.flush()
    from bangla_gpt_api.routers.deps import _default_school

    school = _default_school(db)
    assert school.code == "BGPT-DEFAULT"
    # the caller's flushed-but-uncommitted work survives the get-or-create
    assert db.execute(select(func.count(User.id))).scalar_one() == 1
    again = _default_school(db)
    assert again.id == school.id
    db.close()


def test_common_default_school_delegates_to_deps_helper(tmp_path) -> None:
    from bangla_gpt_api.routers.common import _default_school as common_default_school
    from bangla_gpt_api.routers.deps import _default_school as deps_default_school

    db = _orm_db(tmp_path)
    assert common_default_school(db).id == deps_default_school(db).id
    db.close()


# ---------- BE-06: typed response schemas (no bare dict) ----------


def test_former_dict_ops_have_typed_schemas(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    for path, ref in (
        ("/auth/mfa/verify", "MfaVerifyOut"),
        ("/auth/mfa/disable", "MfaDisableOut"),
        ("/admin/maintenance/purge", "PurgeReportOut"),
        ("/admin/system/info", "SystemInfoOut"),
    ):
        content = paths[path]["post" if path != "/admin/system/info" else "get"]["responses"][
            "200"
        ]["content"]["application/json"]["schema"]
        assert ref in str(content), (path, content)
    assert ref in schema["components"]["schemas"]


# ---------- OPS-06: /ready probes the cache/revocation store ----------


def test_ready_fails_when_cache_ping_fails(client: TestClient, monkeypatch) -> None:
    cache = client.app.state.ctx.cache

    def _boom() -> bool:
        raise RuntimeError("redis down")

    monkeypatch.setattr(cache, "ping", _boom)
    res = client.get("/ready")
    assert res.status_code == 503
    assert res.json()["detail"]["code"] == "cache_unavailable"


# ---------- OPS-11: structured log envelope ----------


def test_json_log_envelope_carries_ts_level_service(caplog) -> None:
    import json
    import logging

    from bangla_gpt_api.logging_config import json_log

    logger = logging.getLogger("tier2.envelope")
    with caplog.at_level(logging.INFO, logger="tier2.envelope"):
        json_log(logger, logging.INFO, "envelope_probe", answer=42)
    record = next(r for r in caplog.records if "envelope_probe" in r.getMessage())
    payload = json.loads(record.getMessage())
    assert payload["event"] == "envelope_probe"
    assert payload["level"] == "INFO"
    assert payload["service"] == "bangla-gpt-api"
    assert payload["ts"]


# ---------- OPS-07: worker can import guards without building the web app ----------


def test_main_import_can_skip_default_app_for_worker() -> None:
    import os
    import subprocess
    import sys

    env = {**os.environ, "BGPT_SKIP_DEFAULT_APP": "1", "PYTHONIOENCODING": "utf-8"}
    code = (
        "from bangla_gpt_api.main import app, enforce_production_safety;"
        "assert app is None; assert callable(enforce_production_safety); print('ok')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        cwd=Path(__file__).resolve().parents[1],
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ok" in proc.stdout


# ---------- Batch 5: compose hardening + backup heartbeat/alerts ----------


def _compose() -> dict:
    import yaml

    return yaml.safe_load(
        (Path(__file__).resolve().parents[3] / "docker-compose.yml").read_text(encoding="utf-8")
    )


def test_api_and_worker_drop_capabilities() -> None:
    services = _compose()["services"]
    for name in ("api", "worker"):
        svc = services[name]
        assert svc.get("cap_drop") == ["ALL"], name
        assert "no-new-privileges:true" in svc.get("security_opt", []), name


def test_redis_persists_and_never_evicts_security_keys() -> None:
    redis_svc = _compose()["services"]["redis"]
    command = " ".join(redis_svc["command"])
    assert "--appendonly" in command and "noeviction" in command
    assert "allkeys-lru" not in command
    assert any("redis_data" in str(v) for v in redis_svc.get("volumes", []))


def test_worker_env_forwards_sentry_and_pii_key() -> None:
    env = _compose()["services"]["worker"]["environment"]
    assert "SENTRY_DSN" in env and "PII_ENC_KEY" in env


def test_backup_alerts_cover_staleness_and_offsite_failure() -> None:
    alerts = (
        Path(__file__).resolve().parents[3] / "deploy" / "prometheus" / "alerts.yml"
    ).read_text(encoding="utf-8")
    assert "BackupStale" in alerts and "BackupOffsiteFailing" in alerts


def test_backup_loop_writes_heartbeat_and_offsite_marker(tmp_path, monkeypatch) -> None:
    import importlib.util
    import sqlite3
    import types

    root = Path(__file__).resolve().parents[3]
    spec = importlib.util.spec_from_file_location(
        "bgpt_backup_loop2", root / "scripts" / "backup_loop.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    src = tmp_path / "src.db"
    conn = sqlite3.connect(src)
    conn.execute("CREATE TABLE t (x INTEGER)")
    conn.commit()
    conn.close()
    dest = tmp_path / "backups"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{src}")
    monkeypatch.setenv("BACKUP_DIR", str(dest))
    monkeypatch.setenv("OFFSITE_SYNC_CMD", "false")

    import subprocess as _sp

    _real_run = _sp.run

    def _fake_run(argv, **kwargs):  # noqa: ANN001 - boundary fake
        if argv and argv[0] == "sh":
            return types.SimpleNamespace(returncode=0 if "true" in argv[-1] else 1)
        return _real_run(argv, **kwargs)

    monkeypatch.setattr(mod.subprocess, "run", _fake_run)
    mod.run_once()
    prom = dest / "textfile" / "bangla_backup.prom"
    assert prom.exists()
    assert "bgpt_backup_offsite_ok 0" in prom.read_text(encoding="utf-8")
    assert (dest / ".offsite-failed").exists()

    monkeypatch.setenv("OFFSITE_SYNC_CMD", "true")
    mod.run_once()
    assert "bgpt_backup_offsite_ok 1" in prom.read_text(encoding="utf-8")
    assert not (dest / ".offsite-failed").exists()


# ---------- Coverage pins for Tier-2 branches (floors are raise-only) ----------


def test_write_audit_validation_branches(tmp_path) -> None:
    from bangla_gpt_api.security import write_audit, write_revoked_token

    db = _orm_db(tmp_path)
    with pytest.raises(ValueError, match="unknown audit action"):
        write_audit(db, action="bogus", actor_user_id=1, actor_role="admin", target=None, detail={})
    with pytest.raises(ValueError, match="forbidden"):
        write_audit(
            db,
            action="purge",
            actor_user_id=1,
            actor_role="admin",
            target=None,
            detail={"content": "child text must never audit"},
        )
    with pytest.raises(ValueError, match="string keys"):
        write_audit(
            db,
            action="purge",
            actor_user_id=1,
            actor_role="admin",
            target=None,
            detail={1: "x"},  # type: ignore[dict-item]
        )
    write_audit(
        db, action="purge", actor_user_id=None, actor_role="admin", target="t", detail={"count": 1}
    )
    db.commit()

    from datetime import UTC, datetime, timedelta

    from sqlalchemy import func, select

    from bangla_gpt_api.db.models import RevokedToken

    aware = datetime.now(UTC) + timedelta(minutes=5)
    write_revoked_token(db, jti="j1", kind="revoke", expires_at=aware)
    write_revoked_token(db, jti="j1", kind="revoke", expires_at=aware)  # merge: idempotent
    db.commit()
    assert db.execute(select(func.count()).select_from(RevokedToken)).scalar_one() == 1
    row = db.get(RevokedToken, "j1")
    assert row is not None and row.expires_at.tzinfo is None  # stored naive-UTC
    db.close()


def test_convert_legacy_bijoy_query_branches(monkeypatch) -> None:
    from bangla_gpt_api.services import safety

    # detector disagrees -> None (both candidates)
    assert safety.convert_legacy_bijoy_query("What is a cell?") is None
    # detector agrees -> repaired conversion returned
    converted = safety.convert_legacy_bijoy_query("\u2020Zvgvi bvg wK?")
    assert converted is not None and "তোমার" in converted

    def _boom(_text):  # noqa: ANN001 - converter double
        raise IndexError("short fragment")

    monkeypatch.setattr(safety, "convert_bijoy_text", _boom)
    assert safety.convert_legacy_bijoy_query("\u2020Zvgvi bvg wK?") is None

    monkeypatch.setattr(safety, "convert_bijoy_text", lambda _t: "   ")
    assert safety.convert_legacy_bijoy_query("\u2020Zvgvi bvg wK?") is None


def test_export_student_received_assignments_and_short_tests(tmp_path) -> None:
    from bangla_gpt_api.db.models import (
        Assignment,
        AssignmentRecipient,
        ClassRoom,
        ClassStudent,
        School,
        ShortTest,
        Student,
        User,
    )
    from bangla_gpt_api.services.gdpr import build_data_export

    db = _orm_db(tmp_path)
    school = School(name="S", code="S3")
    db.add(school)
    db.flush()
    teacher = User(email="t3@example.com", password_hash="x", role="teacher", school_id=school.id)
    learner = User(email="s3@example.com", password_hash="x", role="student", school_id=school.id)
    db.add_all([teacher, learner])
    db.flush()
    student = Student(name="Kid", class_level=9, user_id=learner.id)
    db.add(student)
    db.flush()
    classroom = ClassRoom(school_id=school.id, class_level=9)
    db.add(classroom)
    db.flush()
    db.add(ClassStudent(classroom_id=classroom.id, student_id=student.id))
    from datetime import UTC, datetime, timedelta

    assignment = Assignment(
        teacher_id=teacher.id,
        subject="গণিত",
        chapter="বীজগণিত",
        due_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1),
    )
    test_row = ShortTest(
        teacher_id=learner.id,  # also teacher-owned: exercises the dedupe skip
        classroom_id=classroom.id,
        subject="গণিত",
        chapter="বীজগণিত",
    )
    own_assignment = Assignment(
        teacher_id=learner.id,
        subject="বিজ্ঞান",
        chapter="পদার্থ",
        due_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1),
    )
    db.add_all([assignment, test_row, own_assignment])
    db.flush()
    from bangla_gpt_api.db.models import QuizAttempt

    attempt = QuizAttempt(student_id=student.id, class_level=9, status="open", total=1, correct=0)
    db.add(attempt)
    db.flush()
    db.add(
        AssignmentRecipient(
            assignment_id=assignment.id, student_id=student.id, attempt_id=attempt.id
        )
    )
    db.add(
        AssignmentRecipient(
            assignment_id=own_assignment.id, student_id=student.id, attempt_id=attempt.id
        )
    )
    db.commit()

    # received-only short test (owned by the teacher): append arc
    received_test = ShortTest(
        teacher_id=teacher.id,
        classroom_id=classroom.id,
        subject="বিজ্ঞান",
        chapter="পদার্থ",
    )
    db.add(received_test)
    db.commit()

    export = build_data_export(db, learner)
    # received-only + owned-and-received (deduped, listed once)
    assert {a["id"] for a in export.assignments} == {assignment.id, own_assignment.id}
    assert {t["id"] for t in export.short_tests} == {test_row.id, received_test.id}
    db.close()


def test_export_parent_and_profileless_arcs(tmp_path) -> None:
    """gdpr branch coverage: parent links loop + profile-less user (97.76% floor)."""
    from bangla_gpt_api.db.models import Parent, ParentStudentLink, Student, User
    from bangla_gpt_api.services.gdpr import build_data_export

    db = _orm_db(tmp_path)
    parent_user = User(email="pp2@example.com", password_hash="x", role="parent")
    student_user = User(email="ss2@example.com", password_hash="x", role="student")
    bare_user = User(email="bare@example.com", password_hash="x", role="admin")
    db.add_all([parent_user, student_user, bare_user])
    db.flush()
    parent = Parent(name="Ma", user_id=parent_user.id)
    student = Student(name="Kid", class_level=9, user_id=student_user.id)
    db.add_all([parent, student])
    db.flush()
    db.add(ParentStudentLink(parent_id=parent.id, student_id=student.id))
    db.commit()

    parent_export = build_data_export(db, parent_user)
    assert parent_export.parent_links == [{"direction": "links", "student_id": student.id}]
    bare_export = build_data_export(db, bare_user)
    assert bare_export.profile == {"type": None}
    db.close()


# ---------- SEC-01 / SEC-07 / F-09 boot validators ----------


def _billable_settings(**overrides) -> Settings:
    base = {
        "env": "production",
        "jwt_secret": "Zk7Qp2XvN8mR4tYcW1bH6jL3sD9fG5aE0uI2oP7xV4qM8nC6rT1wY3zB5",
        "llm_provider": "gemini",
        "gemini_api_key": "test-key-not-real",
        "password_min_length": 15,
    }
    base.update(overrides)
    return Settings(**base)


def test_llm_data_use_unset_refused_with_billable_provider() -> None:
    problems = _validate_llm_data_use(_billable_settings(llm_data_use_tier="unset"))
    assert problems and "LLM_DATA_USE_TIER" in problems[0]


def test_llm_data_use_paid_or_acknowledged_free_passes() -> None:
    assert _validate_llm_data_use(_billable_settings(llm_data_use_tier="paid")) == []
    assert (
        _validate_llm_data_use(
            _billable_settings(llm_data_use_tier="free", llm_data_use_acknowledged=True)
        )
        == []
    )


def test_password_policy_floor_in_production() -> None:
    assert _validate_password_policy(_billable_settings(password_min_length=8))
    assert _validate_password_policy(_billable_settings(password_min_length=15)) == []


def test_embedder_identity_required_when_corpus_configured(tmp_path) -> None:
    empty = _billable_settings(nctb_corpus_dir=str(tmp_path))
    assert _validate_embedder_identity(empty), "missing manifest must fail closed in production"


def test_embedder_identity_declared_local_lane_passes(tmp_path) -> None:
    import json

    manifests = tmp_path / "manifests"
    manifests.mkdir()
    (manifests / "corpus_manifest.json").write_text(
        json.dumps({"derived": {"embedder": {"name": "hash-ngram-local", "dimension": 384}}}),
        encoding="utf-8",
    )
    settings = _billable_settings(nctb_corpus_dir=str(tmp_path))
    assert _validate_embedder_identity(settings) == []
