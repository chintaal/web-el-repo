"""add performance indexes for taxonomy and timetunes hot paths

Revision ID: u6v7w8x9y0z1
Revises: t5u6v7w8x9y0
Create Date: 2026-06-26

Composite indexes for learner-scoped list and analytics queries.
See backend/PERFORMANCE.md Sprint 1.
"""
from typing import Sequence, Union
from alembic import op


revision: str = "u6v7w8x9y0z1"
down_revision: str = "t5u6v7w8x9y0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_areas_learner_sort_order",
        "areas",
        ["learner_id", "sort_order"],
        unique=False,
    )
    op.create_index(
        "ix_topics_learner_area_sort",
        "topics",
        ["learner_id", "area_id", "sort_order"],
        unique=False,
    )
    op.create_index(
        "ix_time_entries_learner_start_time",
        "time_entries",
        ["learner_id", "start_time"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_time_entries_learner_start_time", table_name="time_entries")
    op.drop_index("ix_topics_learner_area_sort", table_name="topics")
    op.drop_index("ix_areas_learner_sort_order", table_name="areas")
