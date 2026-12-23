from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.db.base import Base
from app.db.engine import Database

# ruff: noqa: E501


class DatabaseReadinessError(RuntimeError):
    """Raised when the database cannot satisfy the readiness contract."""


def verify_database_readiness(database: Database) -> None:
    """Check connectivity, expected tables, and the current Alembic revision."""
    try:
        with database.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            table_names = set(inspect(connection).get_table_names())
            missing_tables = set(Base.metadata.tables) - table_names
            if missing_tables or "alembic_version" not in table_names:
                raise DatabaseReadinessError("Database schema is unavailable or incomplete.")
            revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
            if revision != "aa801eca268a":
                raise DatabaseReadinessError("Database schema is not at the required revision.")
    except SQLAlchemyError as error:
        raise DatabaseReadinessError("Database connectivity check failed.") from error