# Local Environment Setup

## Prerequisites
- Windows with Python 3.11.8 and the root `.venv`.
- Node.js 24.16.0 and npm 11.13.0.
- No Docker, cloud account, model download, or external enterprise subscription.

## Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Set-Location frontend
npm install
```

Copy `.env.example` to `.env` only if an override is needed. Copy `frontend/.env.example` to `frontend/.env` only to override the local API base URL. Actual `.env` files are ignored and contain no Phase 2 secrets.

## Local ports
- Backend: `127.0.0.1:8000`
- Frontend: `127.0.0.1:5173`

Both startup scripts fail clearly if their port is already listening; neither terminates another process.