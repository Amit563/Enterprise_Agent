# Backend Foundation

The backend uses FastAPI with an application factory in `backend/app/main.py`. It exposes:

- `GET /`
- `GET /health/live`
- `GET /health/ready`
- `GET /api/v1/info`
- Swagger UI at `/docs`

Settings are loaded through Pydantic Settings. `API_HOST` is validated as loopback-only and wildcard CORS is rejected. Readiness intentionally reports only the implemented application check; it does not claim database, Ollama, Chroma, or MCP health.

`RequestIdMiddleware` generates a UUID4 or accepts only a canonical external UUID4, returns `X-Request-ID`, adds minimal browser security headers, and emits redacted completion/failure logs. Central error handlers return Problem Details-style JSON without implementation details.