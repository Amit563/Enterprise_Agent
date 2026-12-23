# Database Testing and Verification

Automated tests use temporary SQLite databases and Alembic migrations. Coverage includes portable settings, rejection of storage escapes, foreign keys/WAL, exact 15-table schema, deterministic generation, migration-backed seed, duplicate-seed protection, validation, online backup/restore, healthy readiness, unavailable-schema readiness, and preserved Phase 2 behavior.

Native verification uses the same migration, generator, seed, validation, backup, and restore commands. Frontend behavior remains a regression check only because no business UI was introduced.