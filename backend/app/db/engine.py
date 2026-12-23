from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Engine, event
from sqlalchemy.engine import create_engine

from app.core.config import Settings


@dataclass(frozen=True)
class Database:
    """Owns a configured SQLAlchemy engine without creating sessions globally."""

    engine: Engine


def create_database(settings: Settings) -> Database:
    """Create a SQLite engine and configure safe connection-level pragmas."""
    if settings.database_path is not None:
        settings.ensure_storage_directories()

    engine = create_engine(
        settings.resolved_database_url,
        connect_args={
            "check_same_thread": False,
            "timeout": settings.database_busy_timeout_ms / 1000,
        },
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite_connection(dbapi_connection: object, _: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[union-attr]
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute(f"PRAGMA busy_timeout={settings.database_busy_timeout_ms}")
            cursor.execute("PRAGMA synchronous=NORMAL")
            if settings.database_wal_enabled and settings.database_path is not None:
                cursor.execute("PRAGMA journal_mode=WAL")
        finally:
            cursor.close()

    return Database(engine=engine)