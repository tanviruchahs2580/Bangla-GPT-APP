"""Workspace Routes — split from the main.py god-module.

Behavior-identical extraction: same paths, validation, status codes.
Shared context/auth via:mod:`.deps`, shared helpers via:mod:`.common`.
"""

import asyncio
import contextlib
import logging
from datetime import UTC, datetime
from typing import Annotated, Any, cast

from fastapi import APIRouter, Header, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from bangla_gpt_api import jobs as job_policy
from bangla_gpt_api.db.models import (
    AiJob,
    ChapterContent,
    Notification,
    QuestionPaper,
    SavedNote,
    ShortTest,
    TeacherDocument,
    User,
)
from bangla_gpt_api.logging_config import json_log
from bangla_gpt_api.routers._error_contract import AUTH_GUARD_RESPONSES
from bangla_gpt_api.schemas import (
    AiJobIn,
    AiJobOut,
    NoteSourceRef,
    NotificationListOut,
    NotificationOut,
    SavedNoteIn,
    SavedNoteOut,
    WorkloadOut,
)

from .common import (
    _doc_in_for,
    _generate_document,
    _persist_document,
    _record_analytics,
)
from .deps import (
    Ctx,
    CurrentUser,
    DbSession,
    TeacherOrAdminUser,
)

router = APIRouter(responses=AUTH_GUARD_RESPONSES)

#: How long a cancelled job runner waits for an in-flight DB hop before
#: closing its session anyway. The hop is a synchronous SQLAlchemy call in a
#: worker thread; 30 s covers a slow write without letting a wedged thread
#: hold shutdown open (the lifespan drain has its own 20 s bound).
JOB_CANCEL_DB_WAIT_SECONDS = 30.0

#: REL-002: window for the recovery read that follows an idempotency
#: IntegrityError. That read must find a colliding job however old it is --
#: the unique index (``uq_ai_jobs_idempotency``) is the authority on "this
#: key was used", and the sweep only removes rows after
#: ``AI_JOBS_RETENTION_DAYS``. find_idempotent_job bounds its read by a
#: window, so the recovery call passes one wider than any row the index can
#: still collide with (~19 years); the configured
#: ``AI_JOB_IDEMPOTENCY_WINDOW_MINUTES`` still governs the fast path.
_IDEMPOTENCY_RECOVERY_WINDOW_MINUTES = 10_000_000


# --- teacher workload metric ------------------------------------------
# PLANNING ESTIMATES -- minutes a teacher typically spends producing each
# artifact by hand, documented here so the workload endpoint stays auditable.
# They are NOT measured; response always carries estimate=true.
_MINUTES_SAVED_PER_ARTIFACT: dict[str, int] = {
    "question_paper": 180,
    "short_test": 40,
    "lesson_plan": 60,
    "worksheet": 45,
    "study_material": 90,
    "answer_key": 30,
    "homework": 20,
    "rubric": 40,
}

logger = logging.getLogger(__name__)


def _note_out(note: SavedNote) -> SavedNoteOut:
    # Rows written before NoteSourceRef existed may carry unknown keys; project
    # onto the known fields so reading them cannot break the response contract.
    ref = None
    if note.source_ref:
        known = {k: v for k, v in note.source_ref.items() if k in NoteSourceRef.model_fields}
        ref = NoteSourceRef.model_validate(known)
    return SavedNoteOut(
        id=note.id,
        title=note.title,
        body=note.body,
        source=note.source,
        source_ref=ref,
        created_at=note.created_at,
    )


@router.post("/notes", response_model=SavedNoteOut, status_code=201)
def create_note(payload: SavedNoteIn, db: DbSession, user: CurrentUser) -> SavedNoteOut:
    title = (payload.title or payload.body.strip()[:80] or "Note")[:200]
    note = SavedNote(
        user_id=user.id,
        title=title,
        body=payload.body,
        source=payload.source,
        source_ref=payload.source_ref.model_dump(exclude_none=True) if payload.source_ref else None,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return _note_out(note)


@router.get("/notes", response_model=list[SavedNoteOut])
def list_notes(
    db: DbSession, user: CurrentUser, limit: Annotated[int, Query(ge=1, le=100)] = 100
) -> list[SavedNoteOut]:
    rows = (
        db.execute(
            select(SavedNote)
            .where(SavedNote.user_id == user.id)
            .order_by(SavedNote.created_at.desc(), SavedNote.id.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [_note_out(r) for r in rows]


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, db: DbSession, user: CurrentUser) -> Response:
    note = db.get(SavedNote, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(
            status_code=404, detail={"code": "note_not_found", "message": "note not found"}
        )
    db.delete(note)
    db.commit()
    return Response(status_code=204)


# --- in-app notification feed ----------------------------------------


def _notification_out(row: Notification) -> NotificationOut:
    return NotificationOut(
        id=row.id,
        kind=row.kind,
        code=row.code,
        params=dict(row.params or {}),
        link=row.link,
        read_at=row.read_at,
        created_at=row.created_at,
    )


@router.get("/notifications", response_model=NotificationListOut)
def notifications_list(db: DbSession, user: CurrentUser) -> NotificationListOut:
    """The 50 newest notifications of THIS account + unread count."""
    rows = list(
        db.execute(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(50)
        )
        .scalars()
        .all()
    )
    unread = db.execute(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    ).scalar_one()
    return NotificationListOut(items=[_notification_out(r) for r in rows], unread_count=int(unread))


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def notification_mark_read(
    notification_id: int, db: DbSession, user: CurrentUser
) -> NotificationOut:
    row = db.get(Notification, notification_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail={"code": "notification_not_found", "message": "notification not found"},
        )
    if row.read_at is None:  # idempotent: re-marking keeps the first timestamp
        row.read_at = datetime.now(UTC).replace(tzinfo=None)
        db.commit()
        db.refresh(row)
    return _notification_out(row)


# --- background generation jobs (AiJob) --------------------------------

# The runner's DB hops are module-level functions taking (db, job_id) rather
# than closures so the runner coroutine stays inside the C901 complexity
# budget while REL-001 widens its failure handling. Each runs in a worker
# thread via the runner's `_db_call`; the session is the runner's own.


def _ai_job_load(db: Session, job_id: str) -> tuple[AiJob, User] | None:
    """Accept a queued job for running (queued -> generating).

    None when the row or its owner vanished between queue and run.

    DB-10 (2026-12-11): the transition is a compare-and-swap
    (`WHERE status='queued'`), not a read-then-write — a duplicate dispatch
    can no longer double-run a job (double provider spend), and a terminal
    row can no longer be resurrected into `generating`.
    """
    from sqlalchemy import update as core_update

    result = cast(
        CursorResult[Any],
        db.execute(
            core_update(AiJob)
            .where(AiJob.id == job_id, AiJob.status == "queued")
            .values(status="generating", attempts=1)
        ),
    )
    if result.rowcount != 1:  # gone, or already claimed/terminal
        db.rollback()
        return None
    db.commit()
    job = db.get(AiJob, job_id)
    if job is None:  # deleted between claim and load
        return None
    actor = db.get(User, job.user_id)
    if actor is None:
        return None
    return job, actor


def _ai_job_record_attempt(db: Session, job_id: str, attempt: int) -> None:
    db.rollback()
    fresh = db.get(AiJob, job_id)
    if fresh is not None:
        fresh.attempts = attempt
        db.commit()


def _ai_job_mark_validating(db: Session, job_id: str) -> None:
    # F-171: the V step opens here, before the generator call, because the
    # parse/echo/MCQ validation runs inside that call -- the label covers
    # the work it names instead of only the persistence write. The wire
    # value stays `validating` (the web client maps it in CreateHub
    # JOB_LABEL), so no rename reaches the client.
    fresh = db.get(AiJob, job_id)
    if fresh is not None:
        fresh.status = "validating"
        db.commit()


def _ai_job_mark_failed(
    db: Session, job_id: str, exc_type_name: str, actor_role: str | None, attempts: int
) -> str | None:
    """Terminal failure write; returns the failed row's kind (None when the
    row vanished between queue and run), which the caller logs."""
    db.rollback()
    fresh = db.get(AiJob, job_id)
    if fresh is not None:
        if actor_role is None:
            # REL-001: when the run failed before ``_ai_job_load`` returned,
            # the actor was never read -- resolve the role from the row's own
            # owner so the analytics event keeps a truthful actor role.
            actor = db.get(User, fresh.user_id)
            actor_role = actor.role if actor is not None else "unknown"
        fresh.status = "failed"
        fresh.attempts = attempts
        # Exception bodies can carry DB/URL fragments — persist the
        # type name only; full tracebacks stay in server logs.
        fresh.error = exc_type_name
        _record_analytics(
            db,
            fresh.user_id,
            actor_role,
            "ai_job_failed",
            {"kind": fresh.kind, "attempts": attempts},
        )
        db.commit()
        return fresh.kind
    return None


async def _execute_ai_job(app_ctx: Ctx, job_id: str) -> None:
    """Run one AiJob to completion. Runs detached from the request, so it
    opens its OWN session (session_factory) and never touches the request
    session -- the study of jobs.py: `db = session_factory; finally close`.

    Every DB segment is offloaded to a worker thread: this coroutine shares
    the event loop with live SSE streams, and its session is exclusively
    its own, so sequential to_thread hops are safe.

    F-007: the run is bounded-retried. A transient provider failure
    (``jobs.is_transient_failure``) gets another attempt after a backoff
    sleep, up to ``AI_JOB_MAX_ATTEMPTS``; a caller-fixable failure fails on
    the first attempt. Every attempt is counted on the job row, and the
    terminal failure keeps the existing user-visible shape (status ``failed``
    plus the exception TYPE name, never its message).

    REL-001: the failure handling covers the WHOLE run, not only the
    generator call. ``_ai_job_load`` and the persistence hop after a
    successful generation used to sit outside it, so an exception there
    propagated out of the task and left the row non-terminal
    (``generating``/``validating``) -- a state the retention sweep
    deliberately never deletes and the teacher UI polls forever. Both are now
    failed and logged like any other run failure, and the task's
    done-callback logs whatever still escapes.
    """
    db = app_ctx.session_factory()

    def _persist_ready(
        job: AiJob,
        actor: User,
        gen_in: Any,
        chapter: str | None,
        doc_payload: dict,
        attempts: int,
    ) -> None:
        job.attempts = attempts
        db.commit()
        doc = _persist_document(
            db,
            user_id=job.user_id,
            kind=job.kind,
            class_level=gen_in.class_level,
            subject=gen_in.subject,
            chapter=chapter,
            payload=doc_payload,
        )
        job.status = "ready"
        job.result = {"document_id": doc.id}
        job.error = None
        # job lifecycle as sanitized product analytics.
        _record_analytics(
            db,
            job.user_id,
            actor.role,
            "ai_job_ready",
            {"kind": job.kind, "document_id": doc.id},
        )
        db.commit()

    # SHIELD the DB hops: this task is detached, and shutdown (or TestClient's
    # portal close) cancels it after the drain window. A bare
    # `await asyncio.to_thread(commit)` cancelled mid-flight keeps running in
    # its worker thread while the task's finally closes the session —
    # measured as IllegalStateChangeError (close during _prepare_impl) plus
    # "database is locked" on CI. Each section is tracked so cancellation is
    # only observed BETWEEN sections and the finally can wait for the
    # in-flight one before closing.
    in_flight: asyncio.Task | None = None

    async def _db_call(fn, *args, **kwargs):
        nonlocal in_flight
        in_flight = asyncio.ensure_future(asyncio.to_thread(fn, *args, **kwargs))
        return await asyncio.shield(in_flight)

    async def _fail(exc: BaseException, role: str | None, attempt: int) -> None:
        """Terminal failure: mark the row failed, then log it.

        REL-001: shared by EVERY failure path of the run -- the generator
        call, the persistence hop after generation, and a failure before
        ``_ai_job_load`` returned -- so no exception can leave a job row stuck
        at ``queued``/``generating``/``validating`` (the retention sweep skips
        in-flight statuses) without an ``ai_job_failed`` line naming it.
        """
        job_kind = await _db_call(
            _ai_job_mark_failed, db, job_id, type(exc).__name__, role, attempt
        )
        json_log(
            logger,
            logging.WARNING,
            "ai_job_failed",
            job_id=job_id,
            kind=job_kind,
            attempts=attempt,
            error_type=type(exc).__name__,
        )

    async def _attempt(
        job: AiJob, actor: User, attempt: int, max_attempts: int, backoff: tuple[float, ...]
    ) -> bool:
        """One runner execution. True = settled (ready or failed); False = a
        transient failure asked for another attempt (caller sleeps first).

        REL-001: the persistence hop is INSIDE this failure handling. It runs
        after the provider spend, and a DB failure there (lock, connection
        loss, a rejected write) used to propagate out of the task: the row
        stayed `validating`, the retention sweep skips in-flight statuses,
        and the teacher's UI polled a job that could not resolve until the
        next boot -- with no `ai_job_failed` line either.
        """
        try:
            gen_in = _doc_in_for(job.kind, dict(job.payload or {}))
            await _db_call(_ai_job_mark_validating, db, job_id)
            doc_payload, _sources, chapter = await _generate_document(
                app_ctx, db, actor, job.kind, gen_in
            )
        except Exception as exc:
            if job_policy.is_transient_failure(exc) and attempt < max_attempts:
                await _db_call(_ai_job_record_attempt, db, job_id, attempt)
                json_log(
                    logger,
                    logging.WARNING,
                    "ai_job_retry",
                    job_id=job_id,
                    kind=job.kind,
                    attempt=attempt,
                    max_attempts=max_attempts,
                    error_type=type(exc).__name__,
                )
                await asyncio.sleep(backoff[attempt - 1])
                return False
            await _fail(exc, actor.role, attempt)
            return True
        try:
            await _db_call(_persist_ready, job, actor, gen_in, chapter, doc_payload, attempt)
        except Exception as exc:
            await _fail(exc, actor.role, attempt)
            return True
        json_log(
            logger,
            logging.INFO,
            "ai_job_ready",
            job_id=job_id,
            kind=job.kind,
            attempts=attempt,
        )
        return True

    role: str | None = None
    attempt = 0
    try:
        loaded = await _db_call(_ai_job_load, db, job_id)
        if loaded is None:
            return
        job, actor = loaded
        role = actor.role
        max_attempts, backoff = job_policy.ai_job_retry_plan(app_ctx.settings)
        while True:
            attempt += 1
            if await _attempt(job, actor, attempt, max_attempts, backoff):
                return
    except Exception as exc:
        # REL-001: last-resort handler for the sections outside `_attempt` --
        # a ``_ai_job_load`` whose commit failed (the row may still read
        # `queued`) or a failure raised by the failure handling itself.
        # ``_ai_job_mark_failed`` re-reads the row, so the job is failed even
        # when nothing was loaded; anything that escapes even this handler
        # reaches the task's done-callback, which logs it.
        await _fail(exc, role, max(1, attempt))
    finally:
        # Cancelled while a section was in flight: a cancelled task raises at
        # the next await, so wait it out (bounded) before touching the session.
        if in_flight is not None and not in_flight.done():
            with contextlib.suppress(BaseException):
                await asyncio.wait_for(
                    asyncio.shield(in_flight), timeout=JOB_CANCEL_DB_WAIT_SECONDS
                )
        # Still-cancelled at close: the close runs in its worker thread
        # regardless; nothing else touches this session afterwards.
        with contextlib.suppress(BaseException):
            await asyncio.shield(asyncio.to_thread(db.close))


def _job_out(job: AiJob) -> AiJobOut:
    return AiJobOut(
        id=job.id,
        kind=job.kind,
        status=job.status,
        payload=dict(job.payload or {}),
        result=dict(job.result) if job.result is not None else None,
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.post("/teacher/jobs", response_model=AiJobOut, status_code=202)
async def teacher_job_create(
    app_ctx: Ctx,
    payload: AiJobIn,
    db: DbSession,
    teacher: TeacherOrAdminUser,
    idempotency_key: Annotated[str | None, Header(alias=job_policy.IDEMPOTENCY_HEADER)] = None,
) -> AiJobOut:
    """Queue a generation as an AiJob: queued -> generating -> validating
    -> ready (or failed + error). Kind is intentionally not whitelisted at
    the door: an unsupported kind becomes a VISIBLE failed job, which beats
    a bare 422 on a long-running API.

    F-007: an optional ``Idempotency-Key`` header makes creation idempotent
    for the caller's replay window (``AI_JOB_IDEMPOTENCY_WINDOW_MINUTES``).
    A repeat with the same (user, kind, key) returns the job already
    created instead of paying for a second provider generation; the unique
    index is the authority, so two CONCURRENT identical submissions also
    collapse onto one job (the loser replays the winner). A key that is
    present but malformed is a coded 400 -- accepting and ignoring it would
    make the documented replay contract a lie.
    """
    kind = payload.kind[:40]
    try:
        key = job_policy.normalize_idempotency_key(idempotency_key)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_idempotency_key", "message": str(exc)},
        ) from exc
    window = app_ctx.settings.ai_job_idempotency_window_minutes
    if key is not None:
        # DB hop off the event loop like every sibling hop: a slow Postgres
        # round-trip here stalls the loop the SSE streams share.
        existing = await asyncio.to_thread(
            job_policy.find_idempotent_job,
            db,
            user_id=teacher.id,
            kind=kind,
            key=key,
            window_minutes=window,
        )
        if existing is not None:
            json_log(
                logger,
                logging.INFO,
                "ai_job_replayed",
                job_id=existing.id,
                kind=kind,
                user_id=teacher.id,
            )
            return _job_out(existing)

    def _enqueue() -> tuple[AiJob, bool]:
        """Insert the job; return (job, replayed)."""
        job = AiJob(
            user_id=teacher.id,
            kind=kind,
            payload=dict(payload.payload),
            idempotency_key=key,
        )
        db.add(job)
        try:
            db.commit()
        except IntegrityError:
            # Lost the race against a concurrent submission carrying the
            # same key: the unique index is the authority, so replay the
            # winning job rather than answering 500 (or double-charging).
            db.rollback()
            if key is None:
                raise
            # REL-002: this recovery read must NOT be windowed. The failed
            # INSERT just proved (user, kind, key) is taken, so the winner
            # exists by definition -- for a key reused between
            # AI_JOB_IDEMPOTENCY_WINDOW_MINUTES and the retention sweep, the
            # windowed read the fast path used a moment ago found nothing and
            # the client got a 500 with no job, contradicting the replay
            # contract documented in jobs.find_idempotent_job. The window
            # still governs the fast path above and keys that never collided:
            # an aged key whose row the sweep removed inserts a fresh job.
            winner = job_policy.find_idempotent_job(
                db,
                user_id=teacher.id,
                kind=kind,
                key=key,
                window_minutes=_IDEMPOTENCY_RECOVERY_WINDOW_MINUTES,
            )
            if winner is None:
                raise
            return winner, True
        db.refresh(job)
        return job, False

    job, replayed = await asyncio.to_thread(_enqueue)
    if replayed:
        json_log(
            logger,
            logging.INFO,
            "ai_job_replayed",
            job_id=job.id,
            kind=job.kind,
            user_id=teacher.id,
        )
        return _job_out(job)
    task = asyncio.create_task(_execute_ai_job(app_ctx, job.id))
    app_ctx.ai_job_tasks.add(task)

    def _job_task_done(done: asyncio.Task) -> None:
        """Release the strong reference and surface whatever escaped.

        REL-001: the old callback was ``ai_job_tasks.discard`` alone, which
        never retrieved the task's exception: a runner crash was silent
        (asyncio only reports an unretrieved exception at GC time, if at
        all), so the job row's non-terminal state had no matching log line.
        The exception TYPE is logged, never its message -- the message can
        carry DB/URL fragments or payload contents (same rule as the row's
        ``error`` column).
        """
        app_ctx.ai_job_tasks.discard(done)
        if done.cancelled():
            return
        exc = done.exception()
        if exc is not None:
            json_log(
                logger,
                logging.ERROR,
                "ai_job_task_crashed",
                job_id=job.id,
                kind=job.kind,
                error_type=type(exc).__name__,
            )

    task.add_done_callback(_job_task_done)
    json_log(
        logger, logging.INFO, "ai_job_queued", job_id=job.id, kind=job.kind, user_id=teacher.id
    )
    return _job_out(job)


@router.get("/teacher/jobs", response_model=list[AiJobOut])
def teacher_jobs_list(db: DbSession, teacher: TeacherOrAdminUser) -> list[AiJobOut]:
    rows = (
        db.execute(
            select(AiJob)
            .where(AiJob.user_id == teacher.id)
            .order_by(AiJob.created_at.desc(), AiJob.id.desc())
            .limit(50)
        )
        .scalars()
        .all()
    )
    return [_job_out(r) for r in rows]


@router.get("/teacher/jobs/{job_id}", response_model=AiJobOut)
def teacher_job_get(job_id: str, db: DbSession, teacher: TeacherOrAdminUser) -> AiJobOut:
    job = db.get(AiJob, job_id)
    if job is None or (job.user_id != teacher.id and teacher.role != "admin"):
        raise HTTPException(
            status_code=404, detail={"code": "job_not_found", "message": "job not found"}
        )
    return _job_out(job)


# --- teacher workload metric -------------------------------------------


@router.get("/teacher/workload", response_model=WorkloadOut)
def teacher_workload(db: DbSession, teacher: TeacherOrAdminUser) -> WorkloadOut:
    """Real per-artifact row counts from THIS account multiplied by the
    documented planning constants in _MINUTES_SAVED_PER_ARTIFACT. Only
    stored rows are counted; the minutes are estimates, never measured."""

    def count_artifact(model: Any, column: Any, kind: str | None = None) -> int:
        q = select(func.count()).select_from(model).where(column == teacher.id)
        if kind is not None:
            q = q.where(model.kind == kind)
        return int(db.execute(q).scalar_one())

    doc_counts = {
        kind: count_artifact(TeacherDocument, TeacherDocument.teacher_id, kind)
        for kind in ("lesson_plan", "worksheet", "answer_key", "homework", "rubric")
    }
    counts = {
        "question_paper": count_artifact(QuestionPaper, QuestionPaper.teacher_id),
        "short_test": count_artifact(ShortTest, ShortTest.teacher_id),
        # study material = chapters this account authored (content engine)
        "study_material": count_artifact(ChapterContent, ChapterContent.created_by),
        **doc_counts,
    }
    minutes_saved = {k: counts[k] * _MINUTES_SAVED_PER_ARTIFACT[k] for k in counts}
    return WorkloadOut(
        counts=counts,
        minutes_saved=minutes_saved,
        total_minutes_saved=sum(minutes_saved.values()),
        estimate=True,
        methodology=(
            "Counts of artifacts this account generated through the app "
            "(real DB rows) multiplied by documented planning constants: "
            f"{_MINUTES_SAVED_PER_ARTIFACT} minutes typically spent "
            "producing each artifact manually. Planning estimate only -- "
            "not a measured time saving."
        ),
    )
