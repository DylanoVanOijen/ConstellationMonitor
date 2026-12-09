
from pathlib import Path

from alembic import context
from sqlalchemy import pool

from dotenv import load_dotenv

# Load environment variables from the project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

from app.database import Base, engine

# Import all models so they are registered in Base.metadata
import app.models


config = context.config

target_metadata = Base.metadata

def include_name(name, type_, parent_names):
    """Only include tables defined in our SQLAlchemy models."""
    if type_ == "table":
        return name in target_metadata.tables

    return True

def run_migrations_offline():
    url = str(engine.url)

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_name=include_name,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_name=include_name,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
