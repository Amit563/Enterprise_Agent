# Company AI — Phase 1 Architecture Index

**Status:** Phase 1 design baseline | **Date:** 2026-12-23 | **Scope:** localhost POC; no application code is part of this phase.

## Purpose
Company AI is a local enterprise-assistant POC for synthetic company data. It demonstrates grounded policy Q&A, leave workflows, IT support, role/record authorization, local agentic orchestration, MCP tool calling, guardrails, evaluation, and observability without paid APIs, cloud services, Docker, or a GPU.

## Architecture principles
1. **SQLite is authoritative** for users, permissions, HR, ticketing, audit, and workflow records. Chroma is a disposable/rebuildable retrieval projection.
2. **The backend—not the LLM—enforces authorization, validation, idempotency, and workflow decisions.**
3. **Modular monolith first.** One FastAPI process owns business logic; one local MCP server exposes HR, IT, and notification tool groups.
4. **Least data, least model.** Route greetings and deterministic tasks without an LLM; use the 1.5B model only for retrieval-grounded prose or ambiguous requests.
5. **8 GB is a hard design constraint.** One inference at a time, lazy model loading, bounded queues, small contexts, and no duplicate model hosting.
6. **Documents are untrusted input.** Retrieval is permission-filtered and prompt-injection resistant; salary records are excluded from general RAG.
7. **POC core first.** Start with 15 essential SQLite tables, small seed data, BM25+dense retrieval, structured logging, and deterministic workflows. Add advanced tables/features only when their evidence or use case requires them.

## Document map
| # | Document | Primary decisions |
|---:|---|---|
| 01–04 | Overview and requirements | POC scope, capabilities, measurable constraints |
| 05 | Stack evaluation | Windows/license/resource compatibility and exceptions |
| 06–07 | HLD/LLD | modular monolith boundaries and execution flows |
| 08 | Database and ERD | SQLite authoritative model and operational rules |
| 09 | API | `/api/v1` REST contracts |
| 10–12 | RAG, agents, MCP | retrieval, exactly three agents, trusted tools |
| 13–17 | security through observability | identity, threats, recovery, cache, telemetry |
| 18–19 | datasets and evaluation | synthetic-only data and acceptance tests |
| 20–22 | UI, folders, local deployment | React UX, monorepo, localhost topology |
| 23–26 | roadmap, risks, ADRs, completion | phased delivery and Phase 1 evidence |

## Consistency anchors
- Roles/permissions: `13_authentication_and_rbac.md`; database enforcement: `08_database_design_and_erd.md`.
- API request/response semantics: `09_api_design.md`; tool equivalents: `12_mcp_and_tool_calling_design.md`.
- RAG document authorization: `10_rag_architecture.md`; threat controls: `14_ai_security_and_threat_model.md`.
- Resource limits used throughout: one concurrent LLM call, 2,048 initial LLM context tokens, 300/50 token chunks, 384-dimension embedding vectors.

## Phase boundary
This documentation intentionally does **not** install packages, create databases, download models, start services, generate full datasets, or implement product code. Phase 2 begins only after approval.