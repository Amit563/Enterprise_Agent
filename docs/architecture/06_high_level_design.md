# High-Level Design

## Modular monolith topology
```mermaid
flowchart LR
  UI[React/Vite SPA : localhost] --> API[FastAPI Modular Monolith /api/v1]
  API --> AUTH[Authentication + RBAC + record policy]
  API --> SVC[Business services]
  API --> AG[LangGraph router / 3 core agents]
  AG --> RAG[Hybrid RAG]
  AG --> MCP[MCP client boundary]
  MCP --> LOCAL[One local MCP server]
  LOCAL --> HR[HR tool group]
  LOCAL --> IT[IT Support tool group]
  LOCAL --> NTF[Notification tool group]
  SVC --> SQL[(SQLite source of truth)]
  RAG --> SQL
  RAG --> CH[(Chroma vector index)]
  RAG --> OLL[Ollama / Qwen local]
  API --> OBS[Structured logs + local OTel]
  API --> CACHE[SQLite exact cache + Chroma semantic cache]
```

## Layer responsibilities
| Layer | Owns | Must not own |
|---|---|---|
| Frontend | navigation, forms, rendering citations/status | authorization decisions or secrets |
| REST API | request validation, auth middleware, error mapping | direct SQL scattered in routes |
| Authz | JWT verification, RBAC, record predicates | LLM judgment |
| Business services | transactional leave/ticket/document rules | HTTP/UI rendering |
| Agent graph | intent route, bounded tool/retrieval orchestration | final permission checks |
| RAG | authorized retrieval, ranking, citations, grounding | salary retrieval or business writes |
| MCP | narrow tool protocol/identity envelope | bypassing service-layer rules |
| Data access | repositories, migrations, transactions | policy logic in SQL strings |
| Security | guardrails, redaction, rate limits, audits | replacing backend authorization |

## Request path
1. SPA sends bearer token, request ID and optional idempotency key to `/api/v1`.
2. API verifies token and derives a `Principal` (user ID, employee ID, role/permission snapshot, session ID)—never from chat text.
3. Route performs permission/record precheck, Pydantic validation, rate limit and audit intent.
4. Deterministic APIs call services directly. Chat calls intent classifier/router.
5. Graph routes to one of Knowledge/HR/IT Support; functional nodes apply guardrails, cache, retrieval/tool execution, output validation and trace limits.
6. Tool/service commits short SQLite transaction where applicable, emits audit/security/notification records, and returns typed result.
7. API redacts output/log fields and returns standardized response with request ID.

## Agent workflow
```mermaid
flowchart TD
 A[Authenticated chat request] --> G[Input guardrails + rate limit]
 G --> I[TF-IDF Logistic Regression intent]
 I -->|policy| K[Knowledge Agent]
 I -->|leave/profile/salary| H[HR Agent]
 I -->|ticket/troubleshooting| T[IT Support Agent]
 I -->|low confidence| C[Clarify or constrained LLM classifier]
 K --> O[Output grounding/redaction/citations]
 H --> O
 T --> O
 O --> R[Persist message + execution trace]
```

## Trust zones
Browser, documents, chat messages, and model output are untrusted. The trusted enforcement zone begins at FastAPI authentication middleware and includes service/repository transactions. The one local MCP server is still a trust boundary: signed/validated principal context, tool-group allowlist, timeout, and audit are required.

## Deployment stance
Bind services to loopback by default. No public listener, cloud dependency, containers, or external enterprise system is required. Detailed process/storage layout is in `22_local_deployment_architecture.md`.