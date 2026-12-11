"""DB-04/09/11 + SEC-04/05: schema hardening (2026-12-11 Tier-2 audit).

Revision ID: f0a1b2c3d4e5
Revises: c7d9e1f3a5b7
Create Date: 2026-12-11

1. **CHECK constraints** for the invariants still comment-only after the
   H-04 pass: classrooms/teacher_documents class_level 1-12, source/kind/
   status vocabularies (chapter_contents, saved_notes, teacher_documents,
   quiz_attempts), concept_mastery bounds, the closed audit_log action
   vocabulary (SEC-05: the 12 literals every write_audit call site uses),
   RAG generation state + singleton (DB-09).
2. **FKs**: rag_active_generation.generation_id -> rag_index_generations
   (RESTRICT); on Postgres only, rag_vector_chunks.generation_id ->
   rag_index_generations (CASCADE) — that table exists only there.
3. **Indexes** (DB-11): expires_at on the five token/invite tables the
   retention sweep filters on, and (user_id, created_at) on ai_jobs for
   the per-user job list.
4. **revoked_tokens** (SEC-04): the durable token deny-list. The cache
   deny-list dies with its process/Redis eviction, resurrecting revoked
   tokens; logout now also writes here and authentication refuses any
   unexpired jti present, in either store.

Pre-flight: every CHECK/FK is counted first (`WHERE NOT (<condition>)`;
SQL NULL semantics make the count exact). Any violation aborts the
upgrade BEFORE any DDL with the offending table named — clean the rows
(audit them, do not blindly delete children's records) and re-run.
Postgres takes plain ADD CONSTRAINT (deploy window, per a3c5e7f9b1d3);
SQLite uses batch mode. Downgrade reverses everything.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f0a1b2c3d4e5"
down_revision: str | Sequence[str] | None = "c7d9e1f3a5b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: (table, constraint name, condition) mirrors db/models.py __table_args__.
_CHECKS: tuple[tuple[str, str, str], ...] = (
    (
        "quiz_attempts",
        "ck_quiz_attempts_status",
        "status IN ('open', 'graded')",
    ),
    ("classrooms", "ck_classrooms_class_level", "class_level BETWEEN 1 AND 12"),
    (
        "chapter_contents",
        "ck_chapter_contents_source",
        "source IN ('ai', 'teacher')",
    ),
    ("concept_mastery", "ck_concept_mastery_correct_nonneg", "correct >= 0"),
    ("concept_mastery", "ck_concept_mastery_total_nonneg", "total >= 0"),
    ("concept_mastery", "ck_concept_mastery_correct_le_total", "correct <= total"),
    (
        "audit_log",
        "ck_audit_log_action",
        "action IN ('role_change', 'data_export', 'purge', 'qp_finalize', "
        "'impersonation', 'parent_link', 'reindex', 'cross_tenant_denied', "
        "'quiz_proxy_submit', 'kg_rebuild', 'sessions_revoked', 'account_erase')",
    ),
    (
        "teacher_documents",
        "ck_teacher_documents_kind",
        "kind IN ('lesson_plan', 'worksheet', 'answer_key', 'homework', 'rubric')",
    ),
    (
        "teacher_documents",
        "ck_teacher_documents_class_level",
        "class_level BETWEEN 1 AND 12",
    ),
    (
        "saved_notes",
        "ck_saved_notes_source",
        "source IN ('tutor', 'chapter', 'other')",
    ),
    (
        "rag_index_generations",
        "ck_rag_index_generations_state",
        "state IN ('building', 'validated', 'active', 'retained', 'retired', 'failed')",
    ),
    (
        "rag_active_generation",
        "ck_rag_active_generation_singleton",
        "singleton = 1",
    ),
)

#: (index name, table, columns)
_INDEXES: tuple[tuple[str, str, list[str]], ...] = (
    ("ix_password_resets_expires_at", "password_resets", ["expires_at"]),
    ("ix_email_verifications_expires_at", "email_verifications", ["expires_at"]),
    ("ix_parent_invites_expires_at", "parent_invites", ["expires_at"]),
    ("ix_student_invites_expires_at", "student_invites", ["expires_at"]),
    ("ix_school_invites_expires_at", "school_invites", ["expires_at"]),
    ("ix_ai_jobs_user_created", "ai_jobs", ["user_id", "created_at"]),
)

_FK_ACTIVE = "fk_rag_active_generation_generation_id"
_FK_VECTOR = "fk_rag_vector_chunks_generation_id"


def _postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _preflight() -> None:
    bind = op.get_bind()
    problems: list[str] = []
    for table, _name, condition in _CHECKS:
        count = bind.execute(
            sa.text(f"SELECT COUNT(*) FROM {table} WHERE NOT ({condition})")
        ).scalar_one()
        if count:
            problems.append(f"{table} ({condition}): {count} violating row(s)")
    # FK orphans for the new rag_active_generation FK.
    orphans = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM rag_active_generation p "
            "WHERE NOT EXISTS (SELECT 1 FROM rag_index_generations g "
            "WHERE g.generation_id = p.generation_id)"
        )
    ).scalar_one()
    if orphans:
        problems.append(f"rag_active_generation: {orphans} orphan pointer(s)")
    if _postgres():
        vector_orphans = bind.execute(
            sa.text(
                "SELECT COUNT(*) FROM rag_vector_chunks v "
                "WHERE NOT EXISTS (SELECT 1 FROM rag_index_generations g "
                "WHERE g.generation_id = v.generation_id)"
            )
        ).scalar_one()
        if vector_orphans:
            problems.append(f"rag_vector_chunks: {vector_orphans} orphan row(s)")
    if problems:
        raise RuntimeError(
            "schema hardening pre-flight failed; clean these rows first: " + "; ".join(problems)
        )


def _add_check(table: str, name: str, condition: str) -> None:
    if _postgres():
        op.create_check_constraint(name, table, condition)
    else:
        with op.batch_alter_table(table) as batch:
            batch.create_check_constraint(name, condition)


def _drop_check(table: str, name: str) -> None:
    if _postgres():
        op.drop_constraint(name, table, type_="check")
    else:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="check")


def _addFk_active() -> None:
    if _postgres():
        op.create_foreign_key(
            _FK_ACTIVE,
            "rag_active_generation",
            "rag_index_generations",
            ["generation_id"],
            ["generation_id"],
            ondelete="RESTRICT",
        )
    else:
        with op.batch_alter_table("rag_active_generation") as batch:
            batch.create_foreign_key(
                _FK_ACTIVE,
                "rag_index_generations",
                ["generation_id"],
                ["generation_id"],
                ondelete="RESTRICT",
            )


def _drop_fk_active() -> None:
    if _postgres():
        op.drop_constraint(_FK_ACTIVE, "rag_active_generation", type_="foreignkey")
    else:
        with op.batch_alter_table("rag_active_generation") as batch:
            batch.drop_constraint(_FK_ACTIVE, type_="foreignkey")


def upgrade() -> None:
    _preflight()
    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=True),
        sa.CheckConstraint("kind IN ('revoke', 'imp_revoke')", name="ck_revoked_tokens_kind"),
    )
    op.create_index("ix_revoked_tokens_expires_at", "revoked_tokens", ["expires_at"])
    for table, name, condition in _CHECKS:
        _add_check(table, name, condition)
    _addFk_active()
    if _postgres():
        op.create_foreign_key(
            _FK_VECTOR,
            "rag_vector_chunks",
            "rag_index_generations",
            ["generation_id"],
            ["generation_id"],
            ondelete="CASCADE",
        )
    for index_name, table, columns in _INDEXES:
        op.create_index(index_name, table, columns, unique=False)


def downgrade() -> None:
    for index_name, table, _columns in reversed(_INDEXES):
        op.drop_index(index_name, table_name=table)
    if _postgres():
        op.drop_constraint(_FK_VECTOR, "rag_vector_chunks", type_="foreignkey")
    _drop_fk_active()
    for table, name, _condition in reversed(_CHECKS):
        _drop_check(table, name)
    op.drop_index("ix_revoked_tokens_expires_at", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")
