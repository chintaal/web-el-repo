"""add_exclusion_reason_to_chapters

Revision ID: h2i3j4k5l6m7
Revises: g1h2i3j4k5l6
Create Date: 2026-04-06

Add exclusion_reason column to chapters table.
Tracks why a chapter was excluded (manual, auto:preface, auto:index, etc).
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = "h2i3j4k5l6m7"
down_revision = "g1h2i3j4k5l6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chapters",
        sa.Column("exclusion_reason", sa.String(100), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("chapters", "exclusion_reason")
