"""Engine construction and connection posture.

Cross-engine integrity note: PostgreSQL enforces foreign keys and has a
connection pool with pre-ping; SQLite by default enforces **nothing** —
modern connections default ``foreign_keys=OFF``, ``busy_timeout=0`` (an
immediate ``SQLITE_BUSY`` on the first write contention, no waiting) and
``journal_mode=delete`` (readers block the writer). The same application code
therefore had different data-integrity guarantees per engine, and the live
single-file deployment ran with the weakest one. The pragmas below give the
SQLite engine the same contract the app assumes on Postgres:

* ``foreign_keys=ON`` — declarative FK constraints are enforced, so a delete
  path that misses a child row fails loudly instead of leaving orphans
  (tests run this posture too, by construction).
* ``busy_timeout=SQLITE_BUSY_TIMEOUT_MS`` (15 s, see the constant below) — a
  contended write waits for the lock instead of raising ``database is
  locked`` on the first collision.
* ``journal_mode=WAL`` + ``synchronous=NORMAL`` (file databases only) —
  readers never block the single writer, and WAL + NORMAL is the documented
  safe pairing (a power loss can lose the last transactions, never corrupt
  the database). Skipped for ``:memory:`` where it is meaningless.

Applied per connection via a ``connect`` event, because SQLite resets
per-connection state (and ``PRAGMA foreign_keys`` is a no-op inside a
transaction, so it must run on the raw connection before SQLAlchemy starts
one).
"""

import logging
import sqlite3
import time

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from bangla_gpt_api.config import Settings
from bangla_gpt_api.db.base import Base

logger = logging.getLogger(__name__)

#: How long a SQLite write waits for the write lock before raising.
# 15s: the coverage CI leg and single-file production deployments both
# hit multi-second write contention under load; 5s measured "database is
# locked" flakes (CI 2026-10-24, two suites) where 15s absorbed them.
SQLITE_BUSY_TIMEOUT_MS = 15000
#: TCP connect budget for PostgreSQL — a hung host fails the connection
#: attempt instead of blocking the (boot-time or request) caller indefinitely.
POSTGRES_CONNECT_TIMEOUT_SECONDS = 10
#: Pooled connections are recycled after an hour: long enough that a worker
#: reuses warm connections, short enough that a connection to a restarted or
#: failed-over primary is replaced without waiting for an error.
POSTGRES_POOL_RECYCLE_SECONDS = 3600


def _is_memory_sqlite(url: str) -> bool:
    return ":memory:" in url or url.rstrip("/") == "sqlite:"


def _apply_sqlite_pragmas(target: Engine, url: str) -> None:
    """Register per-connection pragmas giving SQLite the Postgres contract."""
    memory = _is_memory_sqlite(url)

    @event.listens_for(target, "connect")
    def _set_pragmas(dbapi_connection: object, _record: object) -> None:
        # The connect listener receives the DBAPI connection untyped; SQLAlchemy
        # invokes it after the driver's own connect() returned.
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]  # DBAPI object arrives untyped
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}")
            if not memory:
                # journal_mode=WAL requires exclusive access and does NOT go
                # through the busy handler: two gunicorn workers booting
                # simultaneously against one file (WEB_CONCURRENCY=2, the
                # shipped default) raced here — the losing worker failed to
                # boot, gunicorn's master gave up, and the container exited
                # ~17s after start (reproduced deterministically, 2026-10-24).
                # Read the current mode first (cheap, lock-free in WAL) and
                # only attempt the switch with a bounded retry loop.
                for _ in range(50):  # <= ~5s, like the busy timeout
                    mode = cursor.execute("PRAGMA journal_mode").fetchone()
                    if str(mode[0]).lower() == "wal":
                        break
                    try:
                        cursor.execute("PRAGMA journal_mode=WAL")
                        break
                    except sqlite3.OperationalError:
                        time.sleep(0.1)
                cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()


def _postgres_connect_args(settings: Settings) -> dict:
    """Connection kwargs for the production Postgres engine.

    ``statement_timeout`` bounds any single statement on a pooled connection
    so a runaway query cannot hold the pool hostage (2026-11-17 audit P2:
    the engine set a TCP connect timeout and nothing else). Operators
    disable it with POSTGRES_STATEMENT_TIMEOUT_MS=0 for migration-style
    long DDL on a dedicated connection. Applied via the libpq ``options``
    parameter, which both psycopg releases honour.
    """
    connect_args: dict = {"connect_timeout": POSTGRES_CONNECT_TIMEOUT_SECONDS}
    timeout_ms = int(settings.postgres_statement_timeout_ms)
    if timeout_ms > 0:
        connect_args["options"] = f"-c statement_timeout={timeout_ms}"
    return connect_args


def make_engine(settings: Settings) -> Engine:
    url = settings.database_url
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if _is_memory_sqlite(url):
            kwargs["poolclass"] = StaticPool
        engine = create_engine(url, **kwargs)
        _apply_sqlite_pragmas(engine, url)
        return engine
    if url.startswith("postgresql"):
        # Production Postgres: pre-ping + modest pool for 2-4 workers.
        # DB-16 (2026-12-11): 10+20 per process x web(-w2)+worker could
        # approach PG's default max_connections=100 on its own; 5+10 keeps
        # the full compose topology near 45. Raise with PgBouncer, not
        # blindly here.
        kwargs["pool_pre_ping"] = True
        kwargs["pool_size"] = 5
        kwargs["max_overflow"] = 10
        kwargs["pool_recycle"] = POSTGRES_POOL_RECYCLE_SECONDS
        kwargs["connect_args"] = _postgres_connect_args(settings)
        engine = create_engine(url, **kwargs)
        _apply_postgres_timezone(engine)
        return engine
    return create_engine(url, **kwargs)


def _apply_postgres_timezone(engine: Engine) -> None:
    """Pin every pooled connection to UTC (DB-15).

    All datetimes are naive-UTC by convention (dialects strip tz on
    store), but server-default timestamps such as
    `answer_log.created_at DEFAULT CURRENT_TIMESTAMP` are evaluated in the
    SESSION timezone on Postgres — a non-UTC database timezone silently
    ages rows differently per deployment. `SET TIME ZONE` per connection
    (session scope) makes the server default speak the same UTC the ORM
    writes everywhere else.
    """

    def _set_tz(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("SET TIME ZONE 'UTC'")
        finally:
            cursor.close()

    try:
        event.listen(engine, "connect", _set_tz)
    except Exception:  # mock engines in unit tests have no event registry
        logger.warning("postgres timezone listener not registered (non-engine target)")


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)
