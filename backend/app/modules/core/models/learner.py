"""Learner — the human using the system (auth bridge to Supabase)."""
from sqlalchemy import BigInteger, Column, DateTime, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class Learner(Base):
    __tablename__ = "learners"
    __table_args__ = {"schema": "core"}

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    external_id = Column(String(255), unique=True, nullable=False, index=True)
    email = Column(String(320), unique=True, nullable=False, index=True)
    display_name = Column(String(255), nullable=True)
    bio = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    profile = relationship(
        "LearnerProfile",
        back_populates="learner",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Learner(id={self.id}, email='{self.email}')>"
