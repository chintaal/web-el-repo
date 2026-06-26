"""Add learner ownership to areas/topics.

Revision ID: p1q2r3s4t5u6
Revises: o9p0q1r2s3t4
Create Date: 2026-04-23
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "p1q2r3s4t5u6"
down_revision = "o9p0q1r2s3t4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("areas", sa.Column("learner_id", sa.BigInteger(), nullable=True))
    op.add_column("topics", sa.Column("learner_id", sa.BigInteger(), nullable=True))

    op.create_foreign_key(
        "fk_areas_learner_id",
        "areas",
        "learners",
        ["learner_id"],
        ["id"],
        source_schema=None,
        referent_schema="core",
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_topics_learner_id",
        "topics",
        "learners",
        ["learner_id"],
        ["id"],
        source_schema=None,
        referent_schema="core",
        ondelete="CASCADE",
    )

    op.create_index("ix_areas_learner_id", "areas", ["learner_id"])
    op.create_index("ix_topics_learner_id", "topics", ["learner_id"])

    # Backfill ownership from already-owned books where possible.
    op.execute(
        sa.text(
            """
            UPDATE topics AS t
            SET learner_id = src.learner_id
            FROM (
                SELECT topic_id, MIN(learner_id) AS learner_id
                FROM books
                WHERE topic_id IS NOT NULL AND learner_id IS NOT NULL
                GROUP BY topic_id
            ) AS src
            WHERE t.id = src.topic_id
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE areas AS a
            SET learner_id = src.learner_id
            FROM (
                SELECT area_id, MIN(learner_id) AS learner_id
                FROM topics
                WHERE learner_id IS NOT NULL
                GROUP BY area_id
            ) AS src
            WHERE a.id = src.area_id
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_topics_learner_id", table_name="topics")
    op.drop_index("ix_areas_learner_id", table_name="areas")
    op.drop_constraint("fk_topics_learner_id", "topics", type_="foreignkey")
    op.drop_constraint("fk_areas_learner_id", "areas", type_="foreignkey")
    op.drop_column("topics", "learner_id")
    op.drop_column("areas", "learner_id")
