from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, index=True)
    learner_id = Column(
        BigInteger,
        ForeignKey("core.learners.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    area_id = Column(Integer, ForeignKey("areas.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    icon = Column(String(50), nullable=True)
    color = Column(String(7), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    area = relationship("Area", back_populates="topics")
    books = relationship("Book", back_populates="topic", cascade="all, delete-orphan",
                         order_by="Book.title")

    def __repr__(self):
        return f"<Topic(id={self.id}, name='{self.name}', area_id={self.area_id})>"
