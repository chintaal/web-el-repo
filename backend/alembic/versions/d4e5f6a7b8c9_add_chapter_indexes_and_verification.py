"""add chapter indexes and verification status

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-03-15

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = 'd4e5f6a7b8c9'
down_revision: str = 'c3d4e5f6a7b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('chapters', sa.Column('global_index', sa.Integer(), nullable=True))
    op.add_column('chapters', sa.Column('local_index', sa.String(30), nullable=True))
    op.add_column('chapters', sa.Column('verification_status', sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column('chapters', 'verification_status')
    op.drop_column('chapters', 'local_index')
    op.drop_column('chapters', 'global_index')
