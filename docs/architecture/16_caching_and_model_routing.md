# Caching and Model Routing

## Initial POC versus optional cache tiers

| Cache | Store | Key / expiry / invalidation |
|---|---|---|
| Static | process constants | greetings/help/versioned; deploy/config change |
| Exact answer | SQLite | initial POC: normalized query + principal scope hash + corpus/prompt/model fingerprint; short TTL; ACL/document/config invalidation |
| Semantic answer | Chroma collection + SQLite metadata | optional after core POC: conservative similarity threshold and same scope/fingerprint; never share scopes |
| Embedding | SQLite/file cache metadata | initial POC only if repeat-ingestion measurement justifies it; text SHA-256 + embedding model version |
| Retrieval | SQLite metadata/optional local cache | optional after baseline; query + scope + corpus/ranker fingerprint |

Cache hit returns only if authorization scope, document ACL, source effective version, prompt/model/ranker configuration and expiry all match. Cache stores references/redacted answer, never credentials or raw restricted data.

## Router

```mermaid
flowchart LR
 Q[request]-->S{static greeting/help?}
 S--yes-->A[template]
 S--no-->D{deterministic business intent?}
 D--yes-->T[validated service/MCP]
 D--no-->C{authorized cache?}
 C--hit-->R[cached grounded result]
 C--miss-->G[hybrid retrieval]
 G-->L[Qwen only if explanation needed]
```

The router starts with one LLM request at a time. The initial POC lazy-loads only embeddings when retrieval is needed; it does not load reranking or Presidio NLP. Serialize ingestion/model-heavy stages, cap output/context, and bypass all model work for static or deterministic paths. Add semantic caching, reranking, or heavy PII NLP only when profiling demonstrates need and headroom. Resource estimates remain estimates until measured on this laptop.