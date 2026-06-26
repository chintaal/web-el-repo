"""Shared test fixtures.

Uses transactional rollback per-test so tests never mutate the real database.
Tables are expected to exist already (via alembic upgrade head).
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import get_db
from app.main import app


@pytest.fixture(scope="session")
def engine():
    """Create a test database engine.

    IMPORTANT: We do NOT call create_all / drop_all here.
    Tables must be created via ``alembic upgrade head`` before running tests.
    This prevents the test suite from destroying production/dev data.
    """
    return create_engine(settings.DATABASE_URL, pool_pre_ping=True)


@pytest.fixture()
def db_session(engine):
    """Provide a transactional database session that rolls back after each test.

    Every INSERT / UPDATE / DELETE made during a test is automatically
    rolled back, keeping the database clean between tests.
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection)()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture()
def client(db_session):
    """FastAPI test client with overridden DB session."""
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
