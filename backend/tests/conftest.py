from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    storage_root = tmp_path / "storage"
    database_path = storage_root / "database" / "test.db"
    active_settings = Settings(
        app_env="test",
        log_level="WARNING",
        storage_root=storage_root,
        database_url=f"sqlite:///{database_path.as_posix()}",
    )
    monkeypatch.setenv("STORAGE_ROOT", str(storage_root))
    monkeypatch.setenv("DATABASE_URL", active_settings.resolved_database_url)
    configuration = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    configuration.set_main_option("script_location", str(Path(__file__).parents[1] / "alembic"))
    configuration.set_main_option("sqlalchemy.url", active_settings.resolved_database_url)
    command.upgrade(configuration, "head")
    return active_settings


@pytest.fixture
def client(settings: Settings) -> Generator[TestClient, None, None]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client