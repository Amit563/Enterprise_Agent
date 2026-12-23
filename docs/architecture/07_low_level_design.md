# Low-Level Design

## Module dependency direction

```text
api -> application services -> domain policies -> repositories -> SQLite/Chroma adapters
api -> chat coordinator -> graph nodes -> RAG/MCP adapters -> services
security middleware -> principal/authorization/guardrails/audit (cross-cutting)
```

Routes depend on services and schemas; services depend on repositories and policies; repositories do not import FastAPI, LangGraph, or UI code. Agent nodes call only typed service/MCP adapters.

## Core types

| Type | Fields / rule |
|---|---|
| `Principal` | immutable `user_id`, `employee_id?`, `session_id`, permission set, role IDs, token ID; created only after JWT validation |
| `RequestContext` | request/correlation ID, principal, locale, clock, client metadata, idempotency key |
| `AuthorizationDecision` | allow/deny, policy code, record scope; default deny |
| `ServiceResult[T]` | typed data, domain code, audit event IDs; no raw exception leaks |
| `AgentState` | bounded summary, principal ref, intent/confidence, route, retrieval IDs, tool results, loop count, trace ID |
| `Citation` | document/version/chunk IDs, title, locator, excerpt hash, relevance; retrieved metadata only |

## Patterns

- One strict Pydantic request schema per endpoint/tool input; prohibit undeclared write fields.
- Services use short unit-of-work transactions: re-read state, authorize record scope, validate transition, mutate, audit/notify, commit.
- SQLAlchemy repositories parameterize all queries; no interpolated user SQL.
- Background work has bounded queues/status; ingestion cannot publish until index reconciliation succeeds.

## Graph functional nodes

```mermaid
stateDiagram-v2
 [*] --> authenticate_context
 authenticate_context --> input_guard
 input_guard --> cache_lookup
 cache_lookup --> deterministic_reply: hit
 cache_lookup --> classify: miss
 classify --> knowledge: policy
 classify --> hr: HR intent
 classify --> it: IT intent
 classify --> clarify: low confidence
 knowledge --> grounding_check
 hr --> tool_result_validate
 it --> tool_result_validate
 grounding_check --> output_guard
 tool_result_validate --> output_guard
 clarify --> output_guard
 output_guard --> persist_trace
 persist_trace --> [*]
```

Hard ceilings: one agent route/request, two tool calls for read tasks or one business write, one LLM generation, three retrieval chunks in prompt, two retries only for safe transient reads, and a per-route wall-clock limit.

## Error and concurrency model

Error envelope: `{"error":{"code":"LEAVE_INVALID_STATE","message":"The leave request can no longer be cancelled.","request_id":"uuid","details":[]}}`. Use 400/401/403/404/409/422/429/503/500 consistently.

FastAPI uses bounded workers for CPU-heavy extraction/ML. A global LLM semaphore is one. SQLite writes are short and serialized through a retry-aware transaction helper; WAL reads remain concurrent. OCR, embedding, reranking and generation are not concurrent by default.