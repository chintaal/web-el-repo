"""add source and page_count to chapters

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-03-14

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = 'c3d4e5f6a7b8'
down_revision: str = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('chapters', sa.Column('source', sa.String(30), nullable=False, server_default='detected'))
    op.add_column('chapters', sa.Column('page_count', sa.Integer(), nullable=True))

    # Backfill page_count from existing data
    op.execute("UPDATE chapters SET page_count = end_page - start_page + 1 WHERE page_count IS NULL")

    # Backfill source from status for existing rows
    op.execute("UPDATE chapters SET source = 'detected' WHERE source = 'detected'")


def downgrade() -> None:
    op.drop_column('chapters', 'page_count')
    op.drop_column('chapters', 'source')
