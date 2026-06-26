"""add_section_type_and_order_to_cuts

Revision ID: 543d0e3e4e76
Revises: 001
Create Date: 2025-11-26 14:59:32.046519

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '543d0e3e4e76'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add section_type column with default value
    op.add_column('cuts', sa.Column('section_type', sa.String(20), nullable=False, server_default='front'))
    
    # Add section_order column with default value and index
    op.add_column('cuts', sa.Column('section_order', sa.Integer(), nullable=False, server_default='0'))
    op.create_index('ix_cuts_section_order', 'cuts', ['section_order'])


def downgrade() -> None:
    # Remove index and columns
    op.drop_index('ix_cuts_section_order', 'cuts')
    op.drop_column('cuts', 'section_order')
    op.drop_column('cuts', 'section_type')
