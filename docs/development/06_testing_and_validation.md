# Testing and Validation

## Backend

Pytest/TestClient covers factory initialization, required endpoints, request-ID generation/validation/header preservation, 404/405/unexpected error safety, CORS allow/deny behavior, and localhost/CORS configuration validation. Tests have no network, database, model, or external-service dependency.

## Frontend

Vitest and Testing Library cover landing-page loading/connected/disconnected states and API-client success, HTTP failure, invalid JSON, and timeout behavior through mocked Fetch responses.

## Commands

```powershell
.\scripts\run_checks.ps1
```

The Phase 2 completion report records the actual command outcomes after implementation validation.