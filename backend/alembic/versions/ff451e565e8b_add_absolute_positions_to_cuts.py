"""add_absolute_positions_to_cuts

Revision ID: ff451e565e8b
Revises: d957ec228022
Create Date: 2025-11-26 15:50:10.952411

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'ff451e565e8b'
down_revision = 'd957ec228022'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add new absolute position columns
    op.add_column('cuts', sa.Column('absolute_y', sa.Float(), nullable=True))
    op.add_column('cuts', sa.Column('absolute_height', sa.Float(), nullable=True))
    
    # For existing records, we'll calculate absolute positions
    # This requires knowing page heights, which we'll do in the application layer
    # For now, just add the columns


def downgrade() -> None:
    op.drop_column('cuts', 'absolute_height')
    op.drop_column('cuts', 'absolute_y')
