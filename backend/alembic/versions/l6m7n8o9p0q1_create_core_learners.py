"""Create core schema with learners only (auth bridge).

Revision ID: l6m7n8o9p0q1
Revises: k5l6m7n8o9p0
Create Date: 2026-04-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "l6m7n8o9p0q1"
down_revision = "k5l6m7n8o9p0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS core")

    op.create_table(
        "learners",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("external_id", sa.String(255), nullable=False, unique=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="core",
    )
    op.create_index("ix_core_learners_external_id", "learners", ["external_id"], schema="core")
    op.create_index("ix_core_learners_email", "learners", ["email"], schema="core")

    op.create_table(
        "learner_profiles",
        sa.Column("learner_id", sa.BigInteger(), nullable=False, primary_key=True),
        sa.Column("preferred_session_duration_minutes", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("preferred_daily_review_count", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("timezone", sa.String(64), nullable=True),
        sa.Column("avg_calibration_error", sa.Float(), nullable=True),
        sa.Column("dominant_learning_style", sa.String(64), nullable=True),
        sa.Column("session_performance_pattern", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("metacognitive_accuracy", sa.Float(), nullable=True),
        sa.Column("illusion_of_knowing_risk", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["learner_id"], ["core.learners.id"], ondelete="CASCADE"),
        schema="core",
    )


def downgrade() -> None:
    op.drop_table("learner_profiles", schema="core")
    op.drop_table("learners", schema="core")
    op.execute("DROP SCHEMA IF EXISTS core")
