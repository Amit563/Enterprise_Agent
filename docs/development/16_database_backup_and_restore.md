# Database Backup and Restore

The backup command uses Python's SQLite online backup API, validates `PRAGMA integrity_check`, and writes a timestamped `.db` plus SHA-256 sidecar into `local_storage/backups`. Backups are confidential local files.

Restore requires a valid sidecar checksum and integrity check, defaults to a separate destination, and refuses existing destinations unless explicitly overridden. Stop the backend before intentionally replacing an active database. Phase 3 verified restore only against a separate test database.