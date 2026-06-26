"""LearnerProfile — explicit preferences for a learner."""
from sqlalchemy import BigInteger, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class LearnerProfile(Base):
    __tablename__ = "learner_profiles"
    __table_args__ = {"schema": "core"}

    learner_id = Column(
        BigInteger,
        ForeignKey("core.learners.id", ondelete="CASCADE"),
        primary_key=True,
    )
    preferred_session_duration_minutes = Column(Integer, nullable=False, default=20)
    preferred_daily_review_count = Column(Integer, nullable=False, default=30)
    timezone = Column(String(64), nullable=True)
    avg_calibration_error = Column(Float, nullable=True)
    dominant_learning_style = Column(String(64), nullable=True)
    session_performance_pattern = Column(JSONB, nullable=False, server_default="{}")
    metacognitive_accuracy = Column(Float, nullable=True)
    illusion_of_knowing_risk = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    learner = relationship("Learner", back_populates="profile")
