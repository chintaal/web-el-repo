"""add_universal_cuts_columns

Revision ID: i3j4k5l6m7n8
Revises: h2i3j4k5l6m7
Create Date: 2026-04-09

Add label, origin_module, metadata (JSONB), and version columns to cuts table
for the universal cuts architecture.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers
revision = "i3j4k5l6m7n8"
down_revision = "h2i3j4k5l6m7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cuts", sa.Column("label", sa.String(255), nullable=True))
    op.add_column("cuts", sa.Column("origin_module", sa.String(50), nullable=True))
    op.add_column("cuts", sa.Column("metadata", JSONB, nullable=True))
    op.add_column("cuts", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    op.drop_column("cuts", "version")
    op.drop_column("cuts", "metadata")
    op.drop_column("cuts", "origin_module")
    op.drop_column("cuts", "label")
