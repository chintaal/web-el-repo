"""chapter_workspace_enhancements

Revision ID: k5l6m7n8o9p0
Revises: j4k5l6m7n8o9
Create Date: 2026-04-17

- Add to cards: topic_key, order
- Add to chapters: processing_status, processing_error
"""
from alembic import op
import sqlalchemy as sa

revision = "k5l6m7n8o9p0"
down_revision = "j4k5l6m7n8o9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Cards: topic traceability + ordering ──
    op.add_column("cards", sa.Column("topic_key", sa.String(255), nullable=True))
    op.add_column("cards", sa.Column("order", sa.Integer(), nullable=False, server_default="0"))
    op.create_index("ix_cards_topic_key", "cards", ["topic_key"])

    # ── Chapters: processing state tracking ──
    op.add_column("chapters", sa.Column("processing_status", sa.String(30), nullable=False, server_default="pending"))
    op.add_column("chapters", sa.Column("processing_error", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("chapters", "processing_error")
    op.drop_column("chapters", "processing_status")
    op.drop_index("ix_cards_topic_key", table_name="cards")
    op.drop_column("cards", "order")
    op.drop_column("cards", "topic_key")
