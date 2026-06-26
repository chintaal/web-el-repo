"""add_cards_table_and_ontology_fields

Revision ID: j4k5l6m7n8o9
Revises: i3j4k5l6m7n8
Create Date: 2026-04-16

- Create cards table (book_id, chapter_id, card_name, front, back, etc.)
- Add to books: cover_image_path, chapter_count, card_count
- Add to chapters: slug, markdown_path, topic_tree_json, notes, card_count
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "j4k5l6m7n8o9"
down_revision = "i3j4k5l6m7n8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Books: new aggregate / ontology columns ──
    op.add_column("books", sa.Column("cover_image_path", sa.String(512), nullable=True))
    op.add_column("books", sa.Column("chapter_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("books", sa.Column("card_count", sa.Integer(), nullable=False, server_default="0"))

    # ── Chapters: workspace columns ──
    op.add_column("chapters", sa.Column("slug", sa.String(255), nullable=True))
    op.add_column("chapters", sa.Column("markdown_path", sa.String(512), nullable=True))
    op.add_column("chapters", sa.Column("topic_tree_json", JSONB, nullable=True))
    op.add_column("chapters", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column("chapters", sa.Column("card_count", sa.Integer(), nullable=False, server_default="0"))
    op.create_index("ix_chapters_slug", "chapters", ["slug"])

    # ── Cards table ──
    op.create_table(
        "cards",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("book_id", sa.Integer(), sa.ForeignKey("books.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("chapter_id", sa.Integer(), sa.ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("card_name", sa.String(512), nullable=False),
        sa.Column("front", sa.Text(), nullable=True),
        sa.Column("back", sa.Text(), nullable=True),
        sa.Column("image_path", sa.String(512), nullable=True),
        sa.Column("card_type", sa.String(50), nullable=False, server_default="basic"),
        sa.Column("source_reference", sa.String(512), nullable=True),
        sa.Column("difficulty", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_cards_book_chapter", "cards", ["book_id", "chapter_id"])


def downgrade() -> None:
    op.drop_table("cards")
    op.drop_index("ix_chapters_slug", table_name="chapters")
    op.drop_column("chapters", "card_count")
    op.drop_column("chapters", "notes")
    op.drop_column("chapters", "topic_tree_json")
    op.drop_column("chapters", "markdown_path")
    op.drop_column("chapters", "slug")
    op.drop_column("books", "card_count")
    op.drop_column("books", "chapter_count")
    op.drop_column("books", "cover_image_path")
