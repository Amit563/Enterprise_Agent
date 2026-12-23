# Phase 2.1 Docker Integration Deferral

## Status

**Deferred — not completed.** Docker integration was approved as a future local deployment enhancement, but implementation and runtime verification are deferred because Docker Desktop's Linux Engine is unavailable on the development workstation.

## Verified environment on 2026-12-23

- Git baseline accepted for continued work: `aa8a608aa939777ceeddaafea1dcf172406f9b8c` on `main`.
- Existing `origin` remote is preserved. No reset, pull, push, force-push, remote removal, or history rewrite was performed.
- Docker CLI 29.10.2 and Docker Compose v5.8.1 are installed.
- WSL2 is available, but `Ubuntu` and `docker-desktop` distributions were stopped.
- Docker commands could not connect to `npipe:////./pipe/dockerDesktopLinuxEngine`; therefore image builds, Compose configuration validation, container startup, health checks, browser integration, resource-limit verification, network verification, and recovery testing were not performed.
- Host resources remain approximately 7.81 GiB RAM, with ports 8000, 8080, and 5173 available at verification time.

## Native Phase 2 regression verification

The existing native workflow remains the verified development path:

| Check | Result |
|---|---|
| Python dependency compatibility | passed: `pip check` |
| Backend lint | passed: Ruff |
| Backend tests | passed: 16 tests |
| Frontend lint | passed: ESLint |
| Frontend strict type check | passed: TypeScript |
| Frontend tests | passed: 7 tests |
| Frontend production build | passed |
| Frontend formatting | passed: Prettier |

The backend test run emitted two existing upstream FastAPI/Starlette deprecation warnings. They did not fail the test suite.

## Phase 3 compatibility direction

Phase 3 will use the existing native Python environment for database development and tests. Docker is not a mandatory dependency for Phase 3 native testing.

Future Phase 3 database configuration must remain container-compatible:

- Use environment-based, repository-relative storage configuration rather than hard-coded user paths.
- Keep SQLite database, backups, generated datasets, and local runtime storage Git-ignored.
- Design migration and backup scripts to accept configurable paths and to operate without Docker.
- Reserve future Docker volume names/documentation for later implementation; do not create unused Docker volumes while the Engine is unavailable.
- Do not require a container network hostname for native code paths.

## Resume conditions for Phase 2.1

Resume Docker work only after Docker Desktop Linux Engine is running and `docker info` reports a populated Server section. At that time, implement and validate Dockerfiles, Nginx, Compose files, local-only networking, health checks, resource limits, startup scripts, container recovery, browser integration, and container security controls.