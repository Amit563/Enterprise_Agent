# Company AI

Company AI is a localhost-only enterprise-assistant proof of concept. Phase 5 adds a role-aware business portal and secured REST workflows for employee records, departments, self salary, leave, IT tickets, notifications, administration, and audit access. Phase 2.1 Docker integration remains deferred.

## Prerequisites

- Windows 11, CPU-only, approximately 8 GB RAM.
- Python 3.11 and the repository-root `.venv`.
- Node.js and npm.
- Google Chrome for browser E2E tests (the local installation is used when present).

## Installation

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Set-Location frontend
npm install
Set-Location ..
```

Copy `.env.example` to `.env` only for local configuration. Never commit `.env`; configure a unique `AUTH_JWT_SECRET` of at least 32 bytes. The API binds only to loopback and CORS must name explicit local frontend origins.

## Database operations

The native database is `local_storage/database/company_ai.db`. It is ignored by Git and must never be deleted or recreated during routine development.

```powershell
.\scripts\db_migrate.ps1
.\scripts\db_validate.ps1
.\scripts\db_backup.ps1
```

The Phase 4 head revision is `c4f9d7e2a1b0` and has 16 application tables. Restore only to a separate target:

```powershell
.\scripts\db_restore.ps1 -Backup .\local_storage\backups\company_ai_YYYYMMDDTHHMMSSZ.db -Destination .\local_storage\database\restore-test.db
```

## Secure administrator bootstrap and account activation

Native seed accounts intentionally stay inactive and have no password hashes. Do not activate them unless explicitly authorized.

```powershell
# Prompts securely for the password; never place a password on the command line.
.\scripts\bootstrap_admin.ps1 -Username local-admin

# Interactive account activation and role management.
.\scripts\activate_user.ps1 -Username employee-name
```

The bootstrap and account-management CLIs use Argon2id passwords, revoke stale sessions where applicable, and protect the last active administrator from deactivation or role removal.

## Authentication configuration and lifecycle

- Passwords use Argon2id (`m=65536`, `t=2`, `p=1`) and two bounded concurrent hash/verification slots.
- Access tokens are short-lived HS256 JWTs, held only in React memory. Validation requires issuer, audience, expiry, issued/not-before, JTI, session ID, token version, and `typ=access`.
- Refresh tokens are opaque `secrets.token_urlsafe(48)` values. Only SHA-256 hashes are persisted; rotation retains a stable logical session/family ID.
- Refresh-token reuse revokes the complete family. Logout revokes the logical session. Password, role, and account-status changes increment token version and revoke sessions.
- The refresh cookie is HttpOnly and scoped to `/api/v1/auth`; the separate readable CSRF cookie is scoped to `/` so the frontend can send `X-CSRF-Token` on state-changing authentication requests.
- Rate limits are bounded and process-local, appropriate only for this single-process localhost POC.

## Run locally

```powershell
.\scripts\start_backend.ps1
# In another terminal
.\scripts\start_frontend.ps1
```

Frontend: `http://127.0.0.1:5173`

API: `http://127.0.0.1:8000`
Readiness: `http://127.0.0.1:8000/health/ready`

## Verification

```powershell
.\.venv\Scripts\python.exe -m pip check
Set-Location backend; ..\.venv\Scripts\python.exe -m ruff check .; ..\.venv\Scripts\python.exe -m pytest -q; Set-Location ..
Set-Location frontend; npm run lint; npm run typecheck; npm run test; npm run test:e2e; npm run format:check; npm run build; Set-Location ..
```

`npm run test:e2e` starts a disposable SQLite database under `.playwright/`, synthetic E2E users, FastAPI on port 8001, and Vite on port 5174. It uses one Chrome worker and never opens the native database. Browser reports, traces, E2E data, runtime databases, backups, generated datasets, and environment secrets are ignored by Git.

## Authorization and documentation

The permission registry supports `EMPLOYEE`, `MANAGER`, `HR`, and `ADMIN` under deny-by-default behavior. HR is not granted salary-any or admin powers; ADMIN does not implicitly receive HR or salary-any powers. Record-level manager-chain checks are implemented as database-query-backed policy helpers. See:

- `docs/architecture/13_authentication_and_rbac.md`
- `docs/architecture/08_database_design_and_erd.md`
- `docs/development/19_phase_4_completion_report.md`
- `docs/development/20_phase_5_business_application_architecture.md`

## Phase 5 business portal

After an authorized account signs in, the portal exposes only server-authorized navigation and data. Employee users can view their profile, own salary, leave balance/history, tickets, and notifications. Managers can view their direct team and authorized pending leave decisions. HR can manage employees/departments and approve eligible leave requests. Admin users manage accounts, audit records, and only ticket work assigned to their linked employee profile.

Business writes use `Idempotency-Key`, record audit events, and keep associated notification/state updates in the same short SQLite transaction. Leave requests reserve balance while pending; approval transfers the reservation to used leave, while rejection or pending cancellation releases it.

## Known limitations

- SQLite is a local single-writer database without encryption at rest or native row-level security.
- Rate limits reset on restart and are neither persistent nor distributed.
- Browser tests cover the authentication UI/lifecycle; password-change and account-deactivation lifecycle behavior is covered by isolated backend tests using disposable databases.
- Docker remains deferred under Phase 2.1.
