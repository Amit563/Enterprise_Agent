# Configuration and Logging

## Configuration

Root `.env.example` has only Phase 2 settings: application metadata, environment, loopback host/port, API prefix, log level, and local Vite CORS origins. No database, LLM, token, secret, or MCP configuration is present.

## Logging

Standard-library logging emits structured JSON to process output. Logged request fields are timestamp, level, request ID, HTTP method/path, status code, duration, and error type for failures. It does not log headers, bodies, passwords, tokens, keys, or business data. OpenTelemetry remains deferred by Phase 1 decision.