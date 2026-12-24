from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from app.core.config import Settings
from app.datasets.generator import DatasetConfig, generate_bundle
from app.db.engine import create_database
from app.db.operations import (
    backup_database,
    generate_datasets,
    restore_database,
    seed_database,
    validate_database,
)


def test_database_settings_resolve_relative_path() -> None:
    settings = Settings(
        storage_root="local_storage",
        database_url="sqlite:///./local_storage/database/company_ai.db",
    )

    assert settings.database_path is not None
    assert settings.database_path.name == "company_ai.db"
    assert settings.database_path.is_relative_to(settings.resolved_storage_root)


def test_database_settings_reject_outside_storage() -> None:
    settings = Settings(
        storage_root="local_storage", database_url="sqlite:///./outside/company_ai.db"
    )

    with pytest.raises(ValueError, match="inside STORAGE_ROOT"):
        _ = settings.database_path


def test_sqlite_connection_enables_foreign_keys_and_wal(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    database_path = storage / "database" / "db.sqlite"
    settings = Settings(
        storage_root=storage,
        database_url=f"sqlite:///{database_path.as_posix()}",
    )
    database = create_database(settings)
    try:
        with database.engine.connect() as connection:
            assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
            assert connection.execute(text("PRAGMA journal_mode")).scalar_one() == "wal"
    finally:
        database.engine.dispose()


def test_generator_is_deterministic() -> None:
    bundle = generate_bundle(DatasetConfig())

    assert bundle == generate_bundle(DatasetConfig())
    intents = bundle["intent_samples"]
    sample_ids_by_split = {
        split: {item["sample_id"] for item in intents if item["split"] == split}
        for split in ("train", "validation", "test")
    }
    scenario_ids_by_split = {
        split: {item["scenario_id"] for item in intents if item["split"] == split}
        for split in ("train", "validation", "test")
    }

    assert sample_ids_by_split["train"].isdisjoint(sample_ids_by_split["validation"])
    assert sample_ids_by_split["train"].isdisjoint(sample_ids_by_split["test"])
    assert sample_ids_by_split["validation"].isdisjoint(sample_ids_by_split["test"])
    assert scenario_ids_by_split["train"].isdisjoint(scenario_ids_by_split["validation"])
    assert scenario_ids_by_split["train"].isdisjoint(scenario_ids_by_split["test"])
    assert scenario_ids_by_split["validation"].isdisjoint(scenario_ids_by_split["test"])


def test_seed_validate_backup_and_restore(settings: Settings) -> None:
    generate_datasets(settings)
    summary = seed_database(settings)
    assert summary["employees"] == 30
    assert validate_database(settings)["status"] == "passed"
    backup = backup_database(settings)
    destination = settings.resolved_storage_root / "database" / "restored.db"
    assert restore_database(backup, destination) == destination
    with pytest.raises(RuntimeError, match="already contains data"):
        seed_database(settings)


def test_schema_has_exactly_sixteen_application_tables(settings: Settings) -> None:
    database = create_database(settings)
    try:
        names = set(inspect(database.engine).get_table_names()) - {"alembic_version"}
        assert len(names) == 16
        assert {
            "users",
            "employees",
            "employee_salaries",
            "idempotency_records",
            "auth_sessions",
        }.issubset(names)
    finally:
        database.engine.dispose()
