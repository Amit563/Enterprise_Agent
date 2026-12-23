# Project Folder Structure

The tree is proposed only; Phase 1 creates architecture documentation and does not create empty application modules.

```text
Enterprise_agent/
├── docs/
│   └── architecture/                 # Phase 1 documents
├── backend/
│   ├── app/
│   │   ├── api/v1/                   # FastAPI routes/schemas
│   │   ├── core/                     # settings, errors, lifecycle
│   │   ├── auth/ security/           # JWT, RBAC, guardrails, audit
│   │   ├── domain/ services/         # business rules/use cases
│   │   ├── repositories/ models/     # SQLAlchemy access/models
│   │   ├── agents/                   # LangGraph nodes/coordinator
│   │   ├── rag/                      # ingest/retrieve/rank/citations
│   │   ├── mcp_client/               # trusted MCP adapters
│   │   ├── cache/ observability/     # local cache/telemetry
│   │   └── evaluation/               # runners/metrics
│   ├── alembic/ tests/ scripts/
│   └── pyproject.toml
├── frontend/
│   ├── src/{app,features,components,api,auth,router,styles,types}/
│   ├── public/ tests/
│   └── package.json
├── mcp_server/                       # one local server, namespaced tool groups
│   ├── common/                       # envelope/schema helpers
│   ├── hr_tools/ it_tools/ notification_tools/
│   └── tests/
├── datasets/
│   ├── specifications/ manifests/ generated_local_gitignored/
│   └── evaluation/
├── tests/
│   ├── integration/ e2e/ security/ performance/ fixtures/
│   └── golden/
├── scripts/                           # setup, seed, backup, index rebuild
├── config/                            # versioned safe defaults, no secrets
├── storage/                           # gitignored sqlite/chroma/uploads/logs/backups
└── .github/workflows/                 # later CI
```

Secrets, SQLite databases, uploads, model files, Chroma data, logs, generated datasets, backups, `.env`, virtual environments and Node modules are ignored. Shared domain contracts should be generated or duplicated deliberately at the API boundary, not imported directly by the frontend from Python.