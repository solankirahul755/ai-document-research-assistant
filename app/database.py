import logging
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL


logger = logging.getLogger(__name__)


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a SQLAlchemy session."""
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def utcnow() -> datetime:
    # SQLite stores naive datetimes; keep the value in UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _add_missing_columns() -> None:
    """Small forward-only migration for the SQLite demo database.

    ``create_all`` never alters an existing table, so new columns are added
    explicitly. This keeps a database created by the old version usable.
    """

    with engine.begin() as connection:
        tables = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        if "chat_messages" in tables:
            columns = {
                row[1]
                for row in connection.exec_driver_sql(
                    "PRAGMA table_info(chat_messages)"
                )
            }

            if "created_at" not in columns:
                connection.exec_driver_sql(
                    "ALTER TABLE chat_messages ADD COLUMN created_at DATETIME"
                )
                logger.info("Added chat_messages.created_at column")


def init_db() -> None:
    # Imported for the side effect of registering the models.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _add_missing_columns()
