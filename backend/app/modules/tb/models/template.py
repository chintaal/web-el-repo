"""
Template ORM Model
==================
SQLAlchemy model for the `cut_templates` table.

Templates are reusable cut layout configurations. A user can draw cuts
on one page, save them as a template, and then apply the same geometric
layout to other pages or books without redrawing.

`cuts_data` stores a JSON array of cut dicts, each with shape:
  {x, y, width, height, section_type, section_order}
Values are stored as native PostgreSQL JSONB, so no serialization is
needed when reading — the ORM hands back Python lists and dicts directly.

Related files:
  - backend/app/modules/tb/schemas/template.py — Pydantic schemas for API I/O
  - backend/app/modules/tb/api/templates.py   — REST endpoints (CRUD + apply)
  - backend/app/modules/tb/models/cut.py       — the Cut model that templates generate
"""
from sqlalchemy import Column, Index, Integer, String, DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.database import Base


class Template(Base):
    __tablename__ = "cut_templates"
    __table_args__ = (
        Index("ix_cut_templates_cuts_data_gin", "cuts_data", postgresql_using="gin"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    
    # JSON array of cut configurations stored as native PostgreSQL JSONB
    # Each cut has: {x, y, width, height, section_type, section_order}
    cuts_data = Column(JSONB, nullable=False, default=list)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<Template(id={self.id}, name='{self.name}')>"
    
    @property
    def cuts(self):
        """Return cuts data as list of dicts (already native from JSONB)"""
        return self.cuts_data if self.cuts_data else []
    
    @cuts.setter
    def cuts(self, value):
        """Set cuts data from list of dicts"""
        self.cuts_data = value
