# Database Migrations

Alembic revision `aa801eca268a` creates the 15 approved application tables. Alembic—not `Base.metadata.create_all()`—is the schema deployment path. The migration environment uses validated application settings, creates only configured storage directories, enables SQLite foreign keys, uses an explicit transaction so the revision marker persists, and enables batch rendering for future SQLite-safe changes.

Use `.\scripts\db_migrate.ps1`. Repeated upgrades are safe after a valid revision marker. Never downgrade or delete a working application database without explicit approval; downgrade tests use disposable databases only.