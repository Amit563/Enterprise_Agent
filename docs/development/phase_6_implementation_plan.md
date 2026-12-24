# Phase 6 Implementation Plan

## Scope

Phase 6 adds a local-only, authenticated general-purpose AI Assistant. It deliberately excludes persistence, multi-turn memory, RAG, documents, embeddings, tools, agents, workflow automation, cloud providers, and Docker deployment.

## Approved design

1. Add the deny-by-default `ai.chat.use` permission to the existing registry and grant it to `EMPLOYEE`, `MANAGER`, `HR`, and `ADMIN` only.
2. Keep `LLM_ENABLED=false` by default. Validate all LLM settings centrally; restrict the Ollama endpoint to loopback HTTP and prohibit arbitrary model selection.
3. Introduce a small provider abstraction with generation, asynchronous token streaming, health check, and model-info operations. The production provider is `ChatOllama`; the test provider is available only when `APP_ENV=test`.
4. Protect generation with a process-local capacity-one gate and bounded per-user rate limiter. These controls are intentionally documented as single-process controls, not distributed controls.
5. Serve authenticated normal and SSE endpoints under `/api/v1`, using existing JWT/session/account/permission checks and existing Problem Details errors. The assistant receives no database session, tools, filesystem access, or business data.
6. Keep chat messages in React component state only. Existing `chat_sessions` and `chat_messages` remain untouched and empty.
7. Use Fetch streaming with an Authorization header; no token is included in a URL. Render output as text, never HTML.
8. Use deterministic mocked provider responses for unit, API, and browser tests. Real Ollama verification, benchmarks, and real-browser smoke are separate required gates.

## Implementation order

1. Add configuration, permission, dependency, and ignore-file changes.
2. Build backend provider, limits, service, schemas, router, and tests.
3. Add frontend API client, assistant UI, portal navigation, styles, and tests.
4. Update disposable E2E environment and add deterministic browser coverage.
5. Run mocked/regression checks.
6. After at least 3 GiB free RAM is confirmed, install official Ollama, pull only `qwen2.5:1.5b`, verify actual model metadata and inference, benchmark, and run real-model smoke testing.

## Runtime status at planning time

Ollama is not installed. The hardware has 7.81 GiB RAM, but only 1.59 GiB was available during the most recent assessment; therefore installation, model download, and inference are intentionally deferred until the approved 3 GiB safety threshold is met.