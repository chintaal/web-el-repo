"""upgrade_to_postgresql_18

Revision ID: g1h2i3j4k5l6
Revises: f1a2b3c4d5e6
Create Date: 2026-04-07

PostgreSQL 18 upgrade:
- Convert cuts_data from Text to JSONB (native JSON storage)
- Add GIN index on cuts_data for JSON queries
- Add composite indexes for common query patterns
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


# revision identifiers, used by Alembic.
revision = 'g1h2i3j4k5l6'
down_revision = 'f1a2b3c4d5e6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Convert cuts_data from Text (JSON string) to native JSONB
    # Step 1: Add a temporary JSONB column
    op.add_column('cut_templates', sa.Column('cuts_data_jsonb', JSONB, nullable=True))

    # Step 2: Migrate existing data — parse JSON text into native JSONB
    op.execute(
        "UPDATE cut_templates SET cuts_data_jsonb = cuts_data::jsonb WHERE cuts_data IS NOT NULL"
    )

    # Step 3: Drop the old Text column
    op.drop_column('cut_templates', 'cuts_data')

    # Step 4: Rename JSONB column to cuts_data
    op.alter_column('cut_templates', 'cuts_data_jsonb', new_column_name='cuts_data', nullable=False)

    # Step 5: Add GIN index for JSONB containment/existence queries
    op.create_index(
        'ix_cut_templates_cuts_data_gin',
        'cut_templates',
        ['cuts_data'],
        postgresql_using='gin',
    )

    # Add composite indexes for common query patterns
    op.create_index('ix_cuts_book_page', 'cuts', ['book_id', 'page_number'])
    op.create_index('ix_cuts_book_section_order', 'cuts', ['book_id', 'section_order'])
    op.create_index('ix_chapters_book_level_order', 'chapters', ['book_id', 'level', 'order'])
    op.create_index('ix_chapters_book_parent', 'chapters', ['book_id', 'parent_id'])


def downgrade() -> None:
    # Remove composite indexes
    op.drop_index('ix_chapters_book_parent', table_name='chapters')
    op.drop_index('ix_chapters_book_level_order', table_name='chapters')
    op.drop_index('ix_cuts_book_section_order', table_name='cuts')
    op.drop_index('ix_cuts_book_page', table_name='cuts')

    # Remove GIN index
    op.drop_index('ix_cut_templates_cuts_data_gin', table_name='cut_templates')

    # Revert JSONB back to Text
    op.add_column('cut_templates', sa.Column('cuts_data_text', sa.Text(), nullable=True))
    op.execute(
        "UPDATE cut_templates SET cuts_data_text = cuts_data::text WHERE cuts_data IS NOT NULL"
    )
    op.drop_column('cut_templates', 'cuts_data')
    op.alter_column('cut_templates', 'cuts_data_text', new_column_name='cuts_data', nullable=False)
