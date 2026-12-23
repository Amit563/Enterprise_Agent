# Phase 3 Implementation Plan

Phase 3 implements only SQLite persistence, Alembic, deterministic fictional data, operational safety, readiness, and tests. It excludes authentication, RBAC enforcement, employee business APIs, workflows, AI, RAG, MCP, and Docker runtime work.

Execution order: install SQLAlchemy/Alembic; define portable settings and 15-table metadata; create the initial migration; generate local synthetic files; migrate; seed an empty database; validate; back up; restore only to a separate destination; verify native health/readiness and regressions.