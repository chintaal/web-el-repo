from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Area(Base):
    __tablename__ = "areas"

    id = Column(Integer, primary_key=True, index=True)
    learner_id = Column(
        BigInteger,
        ForeignKey("core.learners.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    icon = Column(String(50), nullable=True)  # emoji or icon identifier
    color = Column(String(7), nullable=True)  # hex color e.g. #3b82f6
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    topics = relationship("Topic", back_populates="area", cascade="all, delete-orphan",
                          order_by="Topic.sort_order")

    def __repr__(self):
        return f"<Area(id={self.id}, name='{self.name}')>"
