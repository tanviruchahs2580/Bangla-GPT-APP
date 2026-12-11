"""/password reset, change-password and forced rotation flows."""

import json
import logging
import os
import time
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from bangla_gpt_api.config import Settings
from bangla_gpt_api.db.models import PasswordReset
from bangla_gpt_api.main import create_app

PASSWORD = "supersecret1"
SECRET = "test-secret-0123456789abcdef0123456789"


def make_client(tmp_path, **overrides) -> TestClient:
    settings = Settings(
        env="test",
        database_url=f"sqlite:///{tmp_path}/reset.db",
        jwt_secret=SECRET,
        admin_email="root@example.com",
        admin_password=PASSWORD,
        force_admin_password_change=True,
        **overrides,
    )
    return TestClient(create_app(settings))


@pytest.fixture
def client(tmp_path) -> TestClient:
    return make_client(tmp_path)


def _login_headers(client: TestClient, email: str, password: str = PASSWORD) -> dict:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    body = res.json()
    return {
        "Authorization": f"Bearer {body['access_token']}",
        "_must_change_password": body.get("must_change_password"),
    }


def _capture_reset_token(client: TestClient, email: str, caplog: pytest.LogCaptureFixture) -> str:
    with caplog.at_level(logging.INFO):
        response = client.post("/auth/forgot", json={"email": email})
    assert response.status_code == 202
    for record in reversed(caplog.records):
        try:
            payload = json.loads(record.getMessage())
        except ValueError:
            continue
        if payload.get("event") == "password_reset_token_console":
            token = payload["token"]
            caplog.clear()
            return token
    raise AssertionError("console reset token was not logged in non-production")


def test_forgot_is_generic_for_unknown_email(client: TestClient) -> None:
    known = client.post("/auth/forgot", json={"email": "root@example.com"})
    unknown = client.post("/auth/forgot", json={"email": "ghost@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json() == {"status": "accepted"}


def test_reset_flow_changes_password_single_use(
    client: TestClient, tmp_path, caplog: pytest.LogCaptureFixture
) -> None:
    token = _capture_reset_token(client, "root@example.com", caplog)

    res = client.post("/auth/reset", json={"token": token, "new_password": "new-strong-pass-9"})
    assert res.status_code == 200, res.text
    fresh = res.json()["access_token"]
    assert fresh

    # old password no longer works; new one does
    assert (
        client.post(
            "/auth/login", json={"email": "root@example.com", "password": PASSWORD}
        ).status_code
        == 401
    )
    ok = client.post(
        "/auth/login", json={"email": "root@example.com", "password": "new-strong-pass-9"}
    )
    assert ok.status_code == 200
    assert ok.json()["must_change_password"] is False

    # single use: replaying the same token fails
    replay = client.post("/auth/reset", json={"token": token, "new_password": "another-pass-77"})
    assert replay.status_code == 400


def test_reset_rejects_expired_token(client: TestClient, tmp_path) -> None:
    client.post("/auth/forgot", json={"email": "root@example.com"})
    # fabricate an already-expired row directly in the DB
    from sqlalchemy import select as _select

    from bangla_gpt_api.db.session import make_engine, make_session_factory

    engine = make_engine(Settings(database_url=f"sqlite:///{tmp_path}/reset.db"))
    factory = make_session_factory(engine)
    with factory() as db:
        row = db.execute(_select(PasswordReset).limit(1)).scalar_one()
        row.expires_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)
        db.commit()

    res = client.post("/auth/reset", json={"token": "x" * 40, "new_password": "whatever-123"})
    assert res.status_code == 400


def test_new_request_invalidates_previous_tokens(
    client: TestClient, tmp_path, caplog: pytest.LogCaptureFixture
) -> None:
    first = _capture_reset_token(client, "root@example.com", caplog)
    second = _capture_reset_token(client, "root@example.com", caplog)
    assert first != second

    used_old = client.post("/auth/reset", json={"token": first, "new_password": "should-fail-11"})
    assert used_old.status_code == 400

    works = client.post("/auth/reset", json={"token": second, "new_password": "fresh-pass-2299"})
    assert works.status_code == 200


def test_change_password_requires_current_and_rotates(client: TestClient) -> None:
    headers_map = _login_headers(client, "root@example.com")
    headers = {k: v for k, v in headers_map.items() if not k.startswith("_")}
    assert headers_map["_must_change_password"] is True  # bootstrap admin must rotate

    wrong = client.post(
        "/auth/change-password",
        json={"current_password": "wrong", "new_password": "rotated-pass-1"},
        headers=headers,
    )
    # One code, one status: delete-me and both MFA routes answer 401 for a
    # bad current password; change-password used to answer 400, splitting a
    # single refusal into two client behaviors.
    assert wrong.status_code == 401
    assert wrong.json()["detail"]["code"] == "bad_current_password"

    same = client.post(
        "/auth/change-password",
        json={"current_password": PASSWORD, "new_password": PASSWORD},
        headers=headers,
    )
    assert same.status_code == 409  # documented business conflict (AUD-0053)

    changed = client.post(
        "/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "rotated-pass-1"},
        headers=headers,
    )
    assert changed.status_code == 200
    assert changed.json()["must_change_password"] is False

    relogin = client.post(
        "/auth/login", json={"email": "root@example.com", "password": "rotated-pass-1"}
    )
    assert relogin.status_code == 200
    assert relogin.json()["must_change_password"] is False


def test_force_change_blocks_other_endpoints_until_rotated(tmp_path) -> None:
    client = make_client(tmp_path)
    login = client.post("/auth/login", json={"email": "root@example.com", "password": PASSWORD})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert login.json()["must_change_password"] is True

    blocked = client.get("/admin/users", headers=headers)
    assert blocked.status_code == 403
    blocked_ask = client.post(
        "/tutor/ask",
        json={"question": "কোষ কী?", "class_level": 6},
        headers=headers,
    )
    assert blocked_ask.status_code == 403

    # exempt endpoints still work while the change is pending
    assert client.get("/users/me", headers=headers).status_code == 200
    # /users/me/export is deliberately NOT exempt (audit F-11): a forced
    # takeover session must not be able to pull a full data export before
    # rotating the password.
    assert client.get("/users/me/export", headers=headers).status_code == 403

    rotated = client.post(
        "/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "unblocked-99"},
        headers=headers,
    )
    assert rotated.status_code == 200
    new_headers = {"Authorization": f"Bearer {rotated.json()['access_token']}"}
    assert client.get("/admin/users", headers=new_headers).status_code == 200


def test_force_change_does_not_exempt_destructive_me_routes(tmp_path) -> None:
    """The /users/me exemption was method-blind, so a forced-rotation
    session could DELETE the account before rotating the password. The
    exemption exists for the read the change-password screen needs — not
    for the destructive verbs that share the path."""
    client = make_client(tmp_path)
    login = client.post("/auth/login", json={"email": "root@example.com", "password": PASSWORD})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert login.json()["must_change_password"] is True

    assert client.get("/users/me", headers=headers).status_code == 200

    refused = client.request("DELETE", "/users/me", headers=headers, json={"password": PASSWORD})
    assert refused.status_code == 403
    assert refused.json()["detail"]["code"] == "password_change_required"


def test_force_change_flag_follows_setting(tmp_path) -> None:
    # Secure-by-default: bootstrap admin gets a forced rotation even in dev.
    settings = Settings(
        env="development",
        database_url=f"sqlite:///{tmp_path}/dev.db",
        jwt_secret=SECRET,
        admin_email="root@example.com",
        admin_password=PASSWORD,
    )
    client = TestClient(create_app(settings))
    login = client.post("/auth/login", json={"email": "root@example.com", "password": PASSWORD})
    assert login.json()["must_change_password"] is True

    # Opt-out is explicit and honoured.
    settings = Settings(
        env="development",
        database_url=f"sqlite:///{tmp_path}/dev2.db",
        jwt_secret=SECRET,
        admin_email="root@example.com",
        admin_password=PASSWORD,
        force_admin_password_change=False,
    )
    client = TestClient(create_app(settings))
    login = client.post("/auth/login", json={"email": "root@example.com", "password": PASSWORD})
    assert login.json()["must_change_password"] is False


@pytest.fixture(autouse=True)
def _prod_guard_opt_ins():
    """Let this module's production-guard assertions isolate what they test.

    test_production_boot_guard_refuses_insecure_settings walks the production
    validators one at a time with `match=` on the message. Since AUD-0025,
    AUD-0026 and AUD-0027, production also refuses the mock provider, SQLite
    behind multiple workers and a per-process rate limiter, so every case in
    that test trips all three as well and the specific guard under test is no
    longer distinguishable by substring.
    """
    os.environ["ALLOW_MOCK_LLM_IN_PRODUCTION"] = "1"
    os.environ["WEB_CONCURRENCY"] = "1"
    yield


def test_production_boot_guard_refuses_insecure_settings(tmp_path) -> None:
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_app(
            Settings(
                env="production",
                pii_allow_plaintext=False,
                jwt_secret="short",
                admin_email="a@b.com",
                admin_password="longenoughpass1",
            )
        )
    with pytest.raises(RuntimeError, match="ADMIN_EMAIL"):
        create_app(
            Settings(
                env="production",
                pii_allow_plaintext=False,
                jwt_secret="Zk7Qp2XvN8mR4tYcW1bH6jL3sD9fG5aE0uI2oP7xV4qM8nC6rT1wY3zB5",
            )
        )
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        create_app(
            Settings(
                env="production",
                pii_allow_plaintext=False,
                jwt_secret="Zk7Qp2XvN8mR4tYcW1bH6jL3sD9fG5aE0uI2oP7xV4qM8nC6rT1wY3zB5",
                admin_email="a@b.com",
                admin_password="short12",
            )
        )
    with pytest.raises(RuntimeError, match="PII_ENC_KEY"):
        create_app(
            Settings(
                env="production",
                pii_allow_plaintext=False,
                database_url=f"sqlite:///{tmp_path}/prod-guard-nokey.db",
                jwt_secret="Zk7Qp2XvN8mR4tYcW1bH6jL3sD9fG5aE0uI2oP7xV4qM8nC6rT1wY3zB5",
                admin_email="a@b.com",
                admin_password="longenoughpass1",
                allowed_origins="https://app.example.com",
            )
        )
    app = create_app(
        Settings(
            env="production",
            pii_allow_plaintext=False,
            database_url=f"sqlite:///{tmp_path}/prod-guard.db",  # persistent (V8)
            jwt_secret="Zk7Qp2XvN8mR4tYcW1bH6jL3sD9fG5aE0uI2oP7xV4qM8nC6rT1wY3zB5",
            admin_email="a@b.com",
            admin_password="longenoughpass1",
            allowed_origins="https://app.example.com",  # CORS allowlist required in prod
            password_min_length=15,  # SEC-07 production floor (2026-12-11)
            pii_enc_key=Fernet.generate_key().decode(),  # PII encryption required in prod
            smtp_enabled=True,
            smtp_host="smtp.example.com",
            smtp_from="noreply@example.com",
            metrics_require_auth=True,  # SEC-001: /metrics never public in prod
            metrics_token="m" * 32,
        )
    )
    assert app.title == "Bangla GPT API"


def test_rate_limit_backend_validation(tmp_path) -> None:
    with pytest.raises(RuntimeError, match="RATE_LIMIT_BACKEND"):
        create_app(
            Settings(
                env="test",
                database_url=f"sqlite:///{tmp_path}/v.db",
                rate_limit_backend="memcached",
            )
        )
    with pytest.raises(RuntimeError, match="REDIS_URL"):
        create_app(
            Settings(
                env="test", database_url=f"sqlite:///{tmp_path}/r.db", rate_limit_backend="redis"
            )
        )


# --- F-05: password rotation revokes previously issued access tokens ---------


def _bearer(client: TestClient, email: str, password: str = PASSWORD) -> dict:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _bearer_minted_in_the_past(
    client: TestClient, email: str, monkeypatch: pytest.MonkeyPatch
) -> dict:
    """Login with the token clock pinned an hour back (F-161).

    The F-05 epoch comparison is integer-second, so these tests used to sleep
    1.1s to cross a second boundary. Minting the token with a past ``iat``
    makes "issued before the rotation" deterministic with no wall-clock wait;
    only the iat source is patched, never the clock the rotation stamp reads.
    """
    from bangla_gpt_api.auth import security

    class _PastClock:
        @staticmethod
        def time() -> float:
            return time.time() - 3600

    monkeypatch.setattr(security, "time", _PastClock)
    headers = _bearer(client, email)
    monkeypatch.setattr(security, "time", time)
    return headers


def _register_student(client: TestClient, email: str = "kid@example.com") -> dict:
    res = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "name": "Kid",
            "role": "student",
            "guardian_consent": True,
            "class_level": 6,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_change_password_revokes_older_tokens(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register_student(client)
    # second-precision epoch boundary: the old token's iat second must be
    # strictly earlier than the rotation second (injected, not slept for).
    old = _bearer_minted_in_the_past(client, "kid@example.com", monkeypatch)
    assert client.get("/users/me", headers=old).status_code == 200

    res = client.post(
        "/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "rotated-pass-11"},
        headers=old,
    )
    assert res.status_code == 200, res.text
    fresh = res.json()["access_token"]

    # the pre-rotation token is dead immediately; the rotation token lives
    assert client.get("/users/me", headers=old).status_code == 401
    assert client.get("/users/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200
    # and only the new password unlocks the account now
    assert (
        client.post(
            "/auth/login", json={"email": "kid@example.com", "password": PASSWORD}
        ).status_code
        == 401
    )


def test_password_reset_revokes_older_tokens(
    client: TestClient, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register_student(client, "kid2@example.com")
    # second-precision epoch boundary: the old token must be from an earlier
    # second than the rotation (injected, not slept for).
    old = _bearer_minted_in_the_past(client, "kid2@example.com", monkeypatch)

    token = _capture_reset_token(client, "kid2@example.com", caplog)
    res = client.post("/auth/reset", json={"token": token, "new_password": "reset-pass-12"})
    assert res.status_code == 200, res.text
    fresh = res.json()["access_token"]

    assert client.get("/users/me", headers=old).status_code == 401
    assert client.get("/users/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200


def test_token_epoch_denies_stale_and_legacy_tokens(tmp_path) -> None:
    from sqlalchemy import select as _select

    from bangla_gpt_api.auth.security import create_access_token, decode_token
    from bangla_gpt_api.db.models import User as UserModel
    from bangla_gpt_api.db.session import make_engine, make_session_factory

    settings = Settings(
        env="test",
        database_url=f"sqlite:///{tmp_path}/reset.db",
        jwt_secret=SECRET,
        admin_email="root@example.com",
        admin_password=PASSWORD,
        force_admin_password_change=False,
    )
    client = make_client(tmp_path)
    _register_student(client, "kid3@example.com")

    engine = make_engine(settings)
    factory = make_session_factory(engine)
    with factory() as db:
        user = db.execute(
            _select(UserModel).where(UserModel.email == "kid3@example.com")
        ).scalar_one()
        stale_epoch = int(datetime.now(UTC).timestamp()) - 5
        user.sessions_invalidated_at = datetime.fromtimestamp(stale_epoch, UTC)
        db.commit()
        user_id = user.id

    # token minted in an EARLIER second than the epoch is refused...
    stale = create_access_token(
        UserModel(id=user_id, role="student", email="kid3@example.com"),
        settings=settings,
        issued_at=stale_epoch - 1,
    )
    assert client.get("/users/me", headers={"Authorization": f"Bearer {stale}"}).status_code == 401
    # ...a token minted after the epoch still works...
    fresh = create_access_token(
        UserModel(id=user_id, role="student", email="kid3@example.com"),
        settings=settings,
        issued_at=stale_epoch + 1,
    )
    assert client.get("/users/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200

    # a same-second mint shares the epoch second and stays valid
    # (second-precision boundary; PyJWT rejects future iat)
    same_second = create_access_token(
        UserModel(id=user_id, role="student", email="kid3@example.com"),
        settings=settings,
        issued_at=stale_epoch,
    )
    assert (
        client.get("/users/me", headers={"Authorization": f"Bearer {same_second}"}).status_code
        == 200
    )

    # ...and a legacy token with NO iat claim fails closed too
    legacy_payload = decode_token(stale, settings=settings)
    legacy_payload.pop("iat")
    import jwt as pyjwt

    legacy = pyjwt.encode(legacy_payload, settings.jwt_secret, algorithm="HS256")
    assert client.get("/users/me", headers={"Authorization": f"Bearer {legacy}"}).status_code == 401
