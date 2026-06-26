"""
Database Session Management
===========================
Sets up the SQLAlchemy engine and session factory for the Backend service.

Key components:
  Base        — The SQLAlchemy declarative base class. All ORM models
                 (Book, Chapter, Cut, Card, etc.) inherit from this class
                 to register themselves with the metadata used by Alembic.
  engine      — The connection pool to PostgreSQL. Uses connection pooling
                 (pool_size=5, max_overflow=10) for efficient DB access.
  SessionLocal — The session factory. Call `SessionLocal()` to open a new
                 DB session. Sessions are not thread-safe; use one per request.
  get_db()    — FastAPI dependency that yields a session and ensures it is
                 closed after the request, even if an exception is raised.

Usage in a route:
  ```python
  from app.database import get_db
  from fastapi import Depends
  from sqlalchemy.orm import Session

  @router.get("/example")
  def my_route(db: Session = Depends(get_db)):
      ...
  ```

Related files:
  - backend/app/config.py        — provides `settings.DATABASE_URL`
  - backend/app/main.py          — validates the DB connection at startup
  - backend/alembic/             — Alembic migration scripts using `Base.metadata`
  - backend/app/modules/tb/models/ — all ORM models that inherit `Base`
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.config import settings


class Base(DeclarativeBase):
    """Modern SQLAlchemy 2.x declarative base."""
    pass


engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_recycle=settings.DB_POOL_RECYCLE,
    # echo=False: never let SQLAlchemy attach its own StreamHandler.
    # SQL query logging is suppressed via the logging config in main.py instead.
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Database session dependency for FastAPI routes"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
