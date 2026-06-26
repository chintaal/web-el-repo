"""Tighten learner ownership; scope TimeTunes to learners; link entries to topics.

Revision ID: t5u6v7w8x9y0
Revises: s4t5u6v7w8x9
Create Date: 2026-06-26

Part of the Cogito unification: every top-level entity is now rooted at
`core.learners` with a required (NOT NULL) owner FK, instead of the previous
mix of nullable owner columns (areas/topics/books) and completely unscoped
tables (TimeTunes' projects/tags/time_entries). Also adds an optional
`topic_id` on `time_entries` so a tracked session can be attributed to a
library Topic without requiring one.

Backfill strategy for areas/topics/books: if exactly one row exists in
core.learners, any NULL learner_id is assigned to it (true for this
single-tenant dev dataset). If zero or more than one learner exists with
orphaned rows, the migration aborts with a clear message — that data needs
a manual ownership decision before this migration can run safely.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "t5u6v7w8x9y0"
down_revision = "s4t5u6v7w8x9"
branch_labels = None
depends_on = None


def _backfill_or_raise(conn, table: str) -> None:
    orphans = conn.execute(
        sa.text(f"SELECT COUNT(*) FROM {table} WHERE learner_id IS NULL")
    ).scalar_one()
    if not orphans:
        return

    learners = conn.execute(sa.text("SELECT id FROM core.learners")).fetchall()
    if len(learners) != 1:
        raise RuntimeError(
            f"{table} has {orphans} row(s) with NULL learner_id and there are "
            f"{len(learners)} learners in core.learners — cannot safely auto-assign "
            f"an owner. Backfill {table}.learner_id manually, then re-run this migration."
        )

    sole_learner_id = learners[0][0]
    conn.execute(
        sa.text(f"UPDATE {table} SET learner_id = :lid WHERE learner_id IS NULL"),
        {"lid": sole_learner_id},
    )


def upgrade() -> None:
    conn = op.get_bind()

    # --- Tighten areas / topics / books ownership ---------------------
    for table in ("areas", "topics", "books"):
        _backfill_or_raise(conn, table)

    op.alter_column("areas", "learner_id", existing_type=sa.BigInteger(), nullable=False)
    op.alter_column("topics", "learner_id", existing_type=sa.BigInteger(), nullable=False)
    op.alter_column("books", "learner_id", existing_type=sa.BigInteger(), nullable=False)

    # books.learner_id was ON DELETE SET NULL; with NOT NULL now enforced,
    # align it with areas/topics' CASCADE semantics.
    op.drop_constraint("fk_books_learner_id", "books", type_="foreignkey")
    op.create_foreign_key(
        "fk_books_learner_id",
        "books",
        "learners",
        ["learner_id"],
        ["id"],
        source_schema=None,
        referent_schema="core",
        ondelete="CASCADE",
    )

    # --- Scope TimeTunes tables to a learner ---------------------------
    for table in ("projects", "tags", "time_entries"):
        op.add_column(table, sa.Column("learner_id", sa.BigInteger(), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_learner_id",
            table,
            "learners",
            ["learner_id"],
            ["id"],
            source_schema=None,
            referent_schema="core",
            ondelete="CASCADE",
        )
        op.create_index(f"ix_{table}_learner_id", table, ["learner_id"])
        _backfill_or_raise(conn, table)
        op.alter_column(table, "learner_id", existing_type=sa.BigInteger(), nullable=False)

    # --- Link time entries into the content graph ----------------------
    op.add_column("time_entries", sa.Column("topic_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_time_entries_topic_id",
        "time_entries",
        "topics",
        ["topic_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_time_entries_topic_id", "time_entries", ["topic_id"])


def downgrade() -> None:
    op.drop_index("ix_time_entries_topic_id", table_name="time_entries")
    op.drop_constraint("fk_time_entries_topic_id", "time_entries", type_="foreignkey")
    op.drop_column("time_entries", "topic_id")

    for table in ("time_entries", "tags", "projects"):
        op.drop_index(f"ix_{table}_learner_id", table_name=table)
        op.drop_constraint(f"fk_{table}_learner_id", table, type_="foreignkey")
        op.drop_column(table, "learner_id")

    op.drop_constraint("fk_books_learner_id", "books", type_="foreignkey")
    op.create_foreign_key(
        "fk_books_learner_id",
        "books",
        "learners",
        ["learner_id"],
        ["id"],
        source_schema=None,
        referent_schema="core",
        ondelete="SET NULL",
    )
    op.alter_column("books", "learner_id", existing_type=sa.BigInteger(), nullable=True)
    op.alter_column("topics", "learner_id", existing_type=sa.BigInteger(), nullable=True)
    op.alter_column("areas", "learner_id", existing_type=sa.BigInteger(), nullable=True)
