# Technology Stack Evaluation

## Compatibility matrix
| Component | Decision | License / Windows / resource assessment |
|---|---|---|
| Python 3.11 | retain | Verified locally. Compatible with selected FastAPI, MCP SDK, and Presidio support range. |
| React + TS + Vite | retain | Suitable local SPA stack; Node is verified locally. Browser memory must be monitored but is modest. |
| FastAPI, Pydantic, SQLAlchemy, Alembic | retain | Mature Python stack; SQLite-friendly when writes are serialized/short. |
| SQLite | retain | Public-domain embedded DB; excellent POC source of truth, but one writer at a time. |
| Ollama + Qwen2.5-1.5B 4-bit | retain with guardrails | Native Windows Ollama is supported and exposes local API. CPU-only inference on this 7.81 GiB device will be slow; run one request, low context, short output. |
| LangChain + LangGraph | retain cautiously | Useful adapters/graph state; confine them to AI modules so business rules do not become framework-coupled. Pin compatible versions in Phase 2. |
| BGE-small-en-v1.5 | retain | 384-dim embeddings fit the stated design; load once/lazily and cache embeddings. Verify model license/card before distribution in Phase 2. |
| ChromaDB | retain as index | Apache-2.0 and supports local persistent Python use. Use embedded persistent mode; do not treat it as authoritative. |
| BM25 + RRF | retain | Low-RAM deterministic Python implementation; store lexical index/rebuild from SQLite document chunks. |
| MiniLM cross-encoder | deferred optional enhancement | Improves ranking but is another transformer in RAM. Do not load in the first working POC; enable only after measured need and RAM headroom. |
| PyMuPDF + Tesseract | retain | PyMuPDF licensing must be reviewed: it is AGPL/commercial, which may constrain future distribution. For this POC, document/license review is required. Tesseract is Apache-2.0 but Windows executable/path installation is separate. |
| TF-IDF + Logistic Regression | retain | scikit-learn approach is CPU-light, explainable, and more reliable than LLM routing for known intents. |
| MCP Python SDK | retain | Current SDK requires Python 3.11+ and supports stdio/HTTP/SSE; local stdio is preferred for this POC. |
| JWT + Argon2 + custom RBAC | retain | Standards-aligned. Use `argon2-cffi`; keep JWT keys local and rotate manually in POC. |
| Microsoft Presidio | deferred optional enhancement | Required architecture capability, but NLP engine/model cost is too high for the initial POC path. Start with validation, data minimization, deny/redact rules and targeted regex checks; add Presidio only after core resource measurement. |
| OpenTelemetry + logging | structured logging mandatory; OTel deferred | Start with structured local logs/request IDs. Add local OTel traces when basic flows work. |
| pytest / Locust / GitHub Actions | pytest mandatory; others deferred | Start with unit/integration security tests. Load testing and CI follow once a local baseline exists. |

## Unsuitable or risk-bearing selections
1. **8 GB combined runtime is the principal risk.** Qwen, embeddings, MiniLM reranker, spaCy/Presidio, Chroma, FastAPI and a browser cannot safely be assumed to coexist at peak. Initial POC mitigation: strict one-inference semaphore, lazy embedding load, serialized ingestion, 2,048-token context, 3 final chunks, and no reranker/Presidio NLP. Add optional components only after measurement; never weaken authorization.
2. **PyMuPDF licensing needs an explicit POC distribution decision.** It is not silently replaced. A free alternative such as `pypdf` has weaker extraction; evaluate only if AGPL obligations are unacceptable.
3. **Presidio quality/resource cost.** Retained by requirement, but it is defense-in-depth—not an authorization mechanism—and is not run on every database field.
4. **Chroma API/version churn.** Keep a repository adapter and pin a tested release. An alternative such as FAISS would reduce feature surface but is not selected because the baseline explicitly requires ChromaDB.

## Verified external compatibility notes
Ollama documentation describes Windows-native execution and a localhost API service; its installation/model storage needs significant disk space. MCP Python SDK documentation specifies Python 3.11+ and standard transports including stdio. Microsoft Presidio documentation specifies Python 3.11 support and an NLP-engine requirement; spaCy documents Windows support. Chroma documentation describes Apache-2.0 local persistent use. Validate exact supported versions against the official documentation when dependencies are pinned in Phase 2.

## Phase 2 dependency discipline
Use isolated virtual environments, lockfiles, pinned versions, hashes where feasible, SBOM/dependency review, and a reproducible model manifest. Do not install/download anything in Phase 1.