"""add book_trees table

Revision ID: q2r3s4t5u6v7
Revises: p1q2r3s4t5u6
Create Date: 2026-06-15

Stores the knowledge tree produced by the new tree-cutter parser
(tb/services/tree_parser.py) — one editable JSONB document per book.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "q2r3s4t5u6v7"
down_revision: str = "p1q2r3s4t5u6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "book_trees",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("book_id", sa.Integer(), nullable=False),
        sa.Column("tree_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("parser_version", sa.String(length=20), nullable=False, server_default="1.0"),
        sa.Column("node_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("block_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("figure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="ready"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("detection_method", sa.String(length=30), nullable=True),
        sa.Column("detection_confidence", sa.Float(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["book_id"], ["books.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("book_id", name="uq_book_trees_book_id"),
    )
    op.create_index(op.f("ix_book_trees_id"), "book_trees", ["id"], unique=False)
    op.create_index(op.f("ix_book_trees_book_id"), "book_trees", ["book_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_book_trees_book_id"), table_name="book_trees")
    op.drop_index(op.f("ix_book_trees_id"), table_name="book_trees")
    op.drop_table("book_trees")
