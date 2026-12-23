# Development Roadmap

Security checks, tests and structured logging start early and expand each phase. Each phase completes only after its acceptance criteria and documented evidence pass.

| Phase | Objective and scope | Dependencies / deliverables | Testing, acceptance, risks / completion |
|---:|---|---|---|
| 1 | Requirements and architecture | none; 27 architecture docs | review consistency; complete when this report accepted; risk: assumptions |
| 2 | Environment setup | phase 1; Python/Node venvs, lockfiles, lint/test skeleton | smoke versions/no secrets; complete reproducible local setup; risk dependency conflicts |
| 2.1 | Docker integration (approved, deferred) | phase 2; Dockerfiles, Nginx reverse proxy, Compose, local-only networking, health/resource/recovery evidence | deferred on 2026-12-23 because Docker Desktop Linux Engine was unavailable; not a dependency for Phase 3 native database testing; resume only after Engine startup |
| 3 | DB and small synthetic seed | phase 2; 15-table core, Alembic schema, 30-employee seed specs/fixtures | FK/migration/data validation; complete secure core schema; risk SQLite writes |
| 4 | Auth and RBAC | phase 3; JWT/Argon2/policies/audit | authz/IDOR tests; complete protected APIs; risk privilege gaps |
| 5 | Frontend/backend foundation | phase 4; REST shell/pages/core flows | API/UI error tests; complete login/self-service shell; risk contract drift |
| 6 | Local LLM | phase 2; Ollama/Qwen adapter/model manifest; future Docker profile/volume compatibility | offline smoke/RAM measurements; complete one-call queue; risk CPU latency |
| 7 | Prompt/conversation | 5–6; prompt versions/chat persistence | injection/basic session tests; complete bounded context; risk data leakage |
| 8 | Document ingestion | 3,5; upload/extract/quarantine | MIME/hash/OCR failure tests; complete version lifecycle; risk parser/OCR load |
| 9 | Chunk/embed | 8,6; chunker/BGE/Chroma manifest; future Chroma container/storage compatibility | duplicate/rebuild tests; complete reconciled index; risk RAM |
| 10 | Basic RAG | 9,7; BM25/vector/citations | golden source/ACL tests; complete cited answers; risk weak retrieval |
| 11 | RAG refinement (optional) | 10; RRF, exact cache, conflicts; reranker only with measured headroom | recall/latency tests; complete only needed refinements; risk latency |
| 12 | Intent classifier | 3 datasets; TF-IDF/logistic router | held-out macro-F1; complete safe low-confidence route; risk imbalance |
| 13 | LangGraph orchestration | 10–12; three agent graph/checkpoints | route/loop/failure tests; complete bounded graph; risk overengineering |
| 14 | Tool/MCP | 4–5,13; one local server with HR/IT/notification groups; future backend-container subprocess compatibility | envelope/schema/idempotency tests; complete all contracts; risk identity bypass |
| 15 | Business automation | 14; leave/ticket/notification rules | workflow/state/approval tests; complete deterministic writes; risk duplicate action |
| 16 | AI security | 4,10,14; guardrails/PII/rate/security events | injection/PII/IDOR corpus; complete defense-in-depth; risk false negatives |
| 17 | Reliability/performance | 6–16; backups/limits/exact cache/resource monitor | fault/recovery tests; add load test only after core baseline; risk 8 GB ceiling |
| 18 | Observability | 4 onward; structured logs/dashboard; OTel optional; future container-aware log/resource collection | redaction/correlation tests; complete local views; risk log volume |
| 19 | Evaluation/testing | all; small golden runners, pytest; CI/Locust optional | acceptance suite/reports; scale datasets only for evaluation; risk flaky LLM metrics |
| 20 | Final local POC | 19; deployment guide/demo/reset scripts; complete Docker Compose deployment when Phase 2.1 is resumed | full E2E/security/restore demo; complete approved localhost release; risk unresolved resource results |

No phase silently substitutes a paid service, starts a later phase before dependencies are accepted, or weakens authorization to improve demo completion.