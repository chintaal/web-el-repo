"""add parent_id to chapters

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-03-14

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = 'b2c3d4e5f6a7'
down_revision: str = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('chapters', sa.Column('parent_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_chapters_parent_id'), 'chapters', ['parent_id'], unique=False)
    op.create_foreign_key(
        'fk_chapters_parent_id',
        'chapters', 'chapters',
        ['parent_id'], ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    op.drop_constraint('fk_chapters_parent_id', 'chapters', type_='foreignkey')
    op.drop_index(op.f('ix_chapters_parent_id'), table_name='chapters')
    op.drop_column('chapters', 'parent_id')
