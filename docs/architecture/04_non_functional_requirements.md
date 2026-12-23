# Non-Functional Requirements

## Constraints
- Windows localhost, CPU-only, about 8 GB RAM; Python 3.11; no Docker/Kubernetes; no paid APIs/cloud services.
- One concurrent LLM generation initially. Background ingestion and interactive inference must not run model-heavy stages simultaneously.
- All business persistence uses SQLite with foreign keys enabled and WAL mode. Chroma is a persistent local index, not authoritative data.

## Quality targets (POC)
| Area | Target | Measurement |
|---|---|---|
| Security | 100% unauthorized-action test rejection | authz integration suite |
| Write safety | 0 duplicate writes for replayed idempotency key | API/MCP tests |
| RAG citations | >=90% citation-to-source correctness on golden set | deterministic evaluator |
| Unknown handling | >=90% correct abstention on unanswerable set | golden evaluator |
| Intent | >=85% macro-F1 on held-out samples | classifier evaluation |
| Responsiveness | deterministic APIs p95 <500 ms excluding local contention; RAG p95 target <20 s | local trace metrics |
| Availability | graceful local degradation, not HA claim | fault-injection tests |

## Maintainability
Typed Pydantic boundaries, SQLAlchemy repositories, Alembic migrations, versioned prompts/configuration, stable error codes, conventional module boundaries, test pyramid, and Markdown ADRs are mandatory.

## Privacy and logging
Logs contain request/session correlation IDs and redacted identifiers only. They must not contain passwords, access/refresh JWTs, raw salary values, or full confidential retrieved chunks. Trace payload capture is opt-in and redacted.

## Accessibility and UX
The React UI must support keyboard navigation, clear loading/error/empty states, cited sources that open authorized document views, and no role-only navigation reliance: API authorization remains decisive.

## Explicit non-goals
No guarantee of real-time multi-user scale, high availability, legal interpretation, perfect PII detection, or LLM correctness. These residual risks are documented in `14` and `24`.