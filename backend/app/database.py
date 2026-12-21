import os
from collections.abc import Generator

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import Settings, get_settings


def build_database_url(settings: Settings, password: str) -> URL:
    """Build the connection URL; credentials are escaped by SQLAlchemy."""
    query = {"sslmode": settings.db_sslmode} if settings.db_sslmode else {}
    return URL.create(
        drivername="postgresql+psycopg",
        username=settings.db_user,
        password=password,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        query=query,
    )


DB_PASSWORD = os.getenv("DB_PASSWORD")

if not DB_PASSWORD:
    raise RuntimeError("DB_PASSWORD environment variable is not set")

_settings = get_settings()

DATABASE_URL = build_database_url(_settings, DB_PASSWORD)

# In production, keep bound SQL parameters (which can contain e-mail
# addresses or other personal data) out of exception messages and logs.
engine = create_engine(
    DATABASE_URL,
    hide_parameters=_settings.is_production,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()