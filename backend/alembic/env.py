from logging.config import fileConfig
from sqlalchemy import engine_from_config
from sqlalchemy import pool
from alembic import context
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import Base
from app.config import settings

from app.models.area import Area  # noqa: F401
from app.models.topic import Topic  # noqa: F401
from app.modules.tb.models.book import Book  # noqa: F401
from app.modules.tb.models.cut import Cut  # noqa: F401
from app.modules.tb.models.chapter import Chapter  # noqa: F401
from app.modules.tb.models.margin import Margin  # noqa: F401
from app.modules.tb.models.template import Template  # noqa: F401
from app.modules.tb.models.book_tree import BookTree  # noqa: F401
from app.modules.core.models.learner import Learner  # noqa: F401
from app.modules.core.models.learner_profile import LearnerProfile  # noqa: F401
from app.modules.timetunes.models import TimeEntry, Project, Tag  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
