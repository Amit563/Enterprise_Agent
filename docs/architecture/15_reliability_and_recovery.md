# Reliability and Recovery

## Rules

- Timeouts: request route budgets, LLM generation budget, 5-second tool reads/10-second writes, bounded DB busy timeout.
- Retries: exponential backoff with jitter for idempotent reads/transient index access only. Never retry a business write after uncertain result; lookup idempotency record first.
- Idempotency: client key plus actor/endpoint/request hash. Same key/hash returns original result; same key/different hash returns conflict.
- Transaction: validate/authz/re-read/write/audit/notification in one short SQLite unit of work. Optimistic version check prevents lost update.
- Agent limits: one route, bounded tool calls, cycle counter, deadline, checkpoint. Stop with explicit partial/degraded result rather than loop.

## Failure matrix

| Failure | Behavior | Recovery |
|---|---|---|
| Qwen/Ollama unavailable | deterministic flows remain; RAG returns degraded/unavailable | health check; restart manually in POC; no fake answer |
| MCP unavailable | no write success claim; typed dependency error | retry safe read; inspect server trace; reconcile idempotency |
| SQLite busy/failure | bounded retry safe operation; 503/409 otherwise | preserve request ID; backup/restore and integrity check |
| Chroma missing/corrupt | restrict to BM25/SQLite authorized fallback | rebuild from published document chunks |
| OCR/extraction failure | keep version quarantined/failed | administrator can inspect/re-upload; prior version remains |
| process crash mid-write | use transaction rollback/idempotency record | query state before retry/resume |

## Backup, restore and human approval

Daily local SQLite backup target (when implemented), before schema migration snapshot, and Chroma manifest/export. Restoration is rehearsed in tests: verify checksums, `foreign_key_check`, migration version, document chunk counts, then rebuild Chroma. Managers/HR explicitly approve/reject leave; document publishing is an authorized human action; no autonomous financial/HR decisions occur.