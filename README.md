# Company AI

Company AI is a free, localhost-only enterprise AI assistant proof of concept. Phase 2 provides the secure FastAPI and React/Vite application foundation; HR, IT, documents, agents, RAG, MCP, authentication, and database capabilities are intentionally deferred to approved later phases.

## Current status

- Phase 1: architecture complete.
- Phase 2: local application foundation.
- No paid service, Docker, Kubernetes, cloud deployment, database, AI model, or model download is required for this phase.

## Hardware and prerequisites

- Windows 11, CPU-only; the project was designed for approximately 8 GB RAM.
- Python 3.11.8 and the existing root `.venv`.
- Node.js 24.16.0 and npm 11.13.0.

## Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Set-Location frontend
npm install
Set-Location ..
```

## Start locally

Backend:

```powershell
.\scripts\start_backend.ps1
```

Frontend, in another PowerShell window:

```powershell
.\scripts\start_frontend.ps1
```

## URLs

- Frontend: `http://127.0.0.1:5173`
- API root: `http://127.0.0.1:8000/`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Liveness: `http://127.0.0.1:8000/health/live`
- Readiness: `http://127.0.0.1:8000/health/ready`
- API information: `http://127.0.0.1:8000/api/v1/info`

## Validation

```powershell
.\scripts\run_checks.ps1
```

## Configuration

Use `.env.example` and `frontend/.env.example` as safe local configuration references. Do not commit actual `.env` files. The backend only accepts a loopback `API_HOST`, and CORS is limited to local Vite origins.

## Troubleshooting

- **Port already in use:** do not terminate unknown processes. Use `Get-NetTCPConnection -State Listen -LocalPort 8000` or `5173`, then use the startup script `-Port` override and matching environment configuration.
- **Backend dependency error:** rerun the backend install command using the root `.venv`.
- **Frontend dependency error:** run `npm install` from `frontend`.
- **PowerShell blocks a script:** use a process-only policy override in the current terminal: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

## Known limitations

This phase intentionally has no persistence, authentication, external integrations, chat, AI model, vector index, or document ingestion. See `docs/architecture/` for the approved phased architecture and `docs/development/` for implementation notes.