"""add gen_prefs to book_trees

Revision ID: r3s4t5u6v7w8
Revises: q2r3s4t5u6v7
Create Date: 2026-06-16

Stores the last-used deck-builder preferences (card_types / front_mode /
subdeck_level) per book tree so the tree-cutter UI re-opens with the same
settings. See tb/services/tree_cut_drafter.DeckPrefs.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "r3s4t5u6v7w8"
down_revision: str = "q2r3s4t5u6v7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "book_trees",
        sa.Column("gen_prefs", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("book_trees", "gen_prefs")
