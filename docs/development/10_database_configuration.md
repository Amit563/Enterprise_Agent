# Database Configuration

`STORAGE_ROOT` defaults to `./local_storage`; `DATABASE_URL` defaults to `sqlite:///./local_storage/database/company_ai.db`. Relative paths resolve from the repository root, not the current shell directory. Absolute Windows paths and Linux volume paths are supported, but file-backed URLs must remain inside `STORAGE_ROOT` to prevent accidental database creation elsewhere.

The engine is synchronous SQLAlchemy 2.x. File-backed SQLite connections enable foreign keys, WAL, `synchronous=NORMAL`, and the configurable busy timeout. Sessions are request-scoped and roll back on exceptions. No session is created at module import.