"""Add learner_id to books table (TB ownership).

This migration is part of Phase 2 auth (see docs/AUTH_ARCHITECTURE.md §8).
It adds a nullable learner_id FK to `books`, linking books to the owner in
`core.learners`.  Nullable so existing (pre-auth) books are not broken.

Revision ID: o9p0q1r2s3t4
Revises: l6m7n8o9p0q1
Create Date: 2026-04-23
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "o9p0q1r2s3t4"
down_revision = "l6m7n8o9p0q1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add learner_id column — nullable so existing rows are not broken.
    op.add_column(
        "books",
        sa.Column(
            "learner_id",
            sa.BigInteger(),
            nullable=True,
        ),
    )

    # Add FK constraint referencing core.learners (cross-schema).
    op.create_foreign_key(
        "fk_books_learner_id",
        "books",
        "learners",
        ["learner_id"],
        ["id"],
        source_schema=None,       # books is in the default schema
        referent_schema="core",   # learners is in the core schema
        ondelete="SET NULL",
    )

    # Index for fast per-learner book lookups.
    op.create_index(
        "ix_books_learner_id",
        "books",
        ["learner_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_books_learner_id", table_name="books")
    op.drop_constraint("fk_books_learner_id", "books", type_="foreignkey")
    op.drop_column("books", "learner_id")
