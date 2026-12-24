# Architecture Decision Records

## ADR-001: Modular monolith with one local MCP server
**Decision:** FastAPI modular monolith owns core services; one stdio MCP server exposes namespaced HR, IT and Notification tool groups. **Why:** it demonstrates MCP while avoiding three child processes and unnecessary operations on an 8 GB laptop. **Consequence:** group-level allowlists and signed identity envelopes preserve tool isolation; split servers only if independently deployed boundaries become necessary.

## ADR-002: SQLite authoritative, Chroma rebuildable
**Decision:** store business/document/chunk metadata in SQLite; Chroma is an index rebuilt from published chunks. **Why:** recoverability and simple local operations. **Consequence:** index reconciliation is mandatory.

## ADR-003: One local 1.5B model path
**Decision:** retain Qwen2.5-1.5B 4-bit via Ollama with one concurrent generation. **Why:** zero API cost and 8 GB constraint. **Consequence:** latency/quality limits; route static/deterministic work away from LLM.

## ADR-004: Deterministic controls outrank agent output
**Decision:** JWT principal, RBAC/record policy, service state machines and idempotency decide critical actions. **Why:** local small LLM cannot be trusted for authorization/business truth. **Consequence:** more service code later, safer outcome.

## ADR-005: Permission-aware hybrid RAG
**Decision:** filtered BM25 + Chroma + RRF + optional serialized MiniLM reranking, citations mandatory. **Why:** robustness with constrained models. **Consequence:** reranker is disabled/deferred if RAM measurements fail.

## ADR-006: Local stdio MCP and mock integrations
**Decision:** stdio MCP child processes and synthetic SQLite-backed services, no Jira/Slack/HRMS. **Why:** no subscriptions/network exposure. **Consequence:** integration realism is intentionally limited.

## ADR-007: Salary excluded from general RAG
**Decision:** salary access is a direct, audited tool/API read only. **Why:** prevent corpus/citation/cache leakage. **Consequence:** salary questions use HR agent/tool, not knowledge retrieval.

## ADR-008: PyMuPDF retained but license gate required
**Decision:** retain requested extractor for POC design and review AGPL/commercial implications before distribution. **Why:** do not silently replace selected stack. **Consequence:** alternative evaluation is a future explicit ADR if needed.

## ADR-009: Fifteen-table initial persistence core
**Decision:** implement users with fixed validated role codes, employees, departments, salary, leave, tickets, notifications, documents/chunks, chat, audit and idempotency first. **Why:** the earlier comprehensive schema would delay a demonstrable POC. **Consequence:** runtime-customizable permissions, separate execution/security/evaluation tables and multi-version histories are deferred extension migrations; service-side RBAC and record authorization remain mandatory from day one.

## ADR-010: Small seed before evaluation-scale data
**Decision:** begin with 30 employees, 14 policy documents, 80 leave records, 120 tickets and compact golden/security samples. **Why:** quick validation and low resource use. **Consequence:** larger targets are generated only for later evaluation/load evidence.

## ADR-011: Sixteenth table for durable secure sessions
**Decision:** add `auth_sessions` in migration `c4f9d7e2a1b0`; retain fixed code-defined role permissions rather than adding runtime RBAC tables. **Why:** secure opaque refresh-token storage, rotation, replay detection, revocation, stable logical logout, and absolute session lifetime cannot be safely implemented with the existing 15 tables. **Consequence:** the approved application-table count is 16; native account activation remains a separate explicit local operation.

## ADR-012: Process-local authentication throttling for localhost POC
**Decision:** use bounded in-memory account/source login throttles and a two-slot Argon2 semaphore. **Why:** this single-process localhost POC must constrain credential-stuffing and Argon2 resource pressure without introducing Redis or an external service. **Consequence:** throttle state resets on restart and is not presented as distributed/persistent lockout.