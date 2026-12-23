# RAG Architecture

## Corpus boundary

Included: approved HR/IT policies, handbook excerpts, and synthetic FAQs. Excluded: salaries, credentials, audit/security evidence, raw chat, and transactional records. Every document/chunk carries domain, classification, department and ACL metadata. Permission filtering occurs before content reaches ranking or Qwen.

## Ingestion

```mermaid
flowchart LR
 U[authorized upload]-->V[file MIME hash page validation]
 V-->X[PyMuPDF extraction]
 X-->O{usable text?}
 O--no-->T[Tesseract OCR queue]
 O--yes-->C[clean metadata]
 T-->C
 C-->D[duplicate/version decision]
 D-->K[300-token chunks 50 overlap]
 K-->E[384-dim BGE embeddings]
 E-->B[SQLite chunks + BM25 projection]
 E-->H[Chroma metadata index]
 H-->P[publish after reconciliation]
```

Allow PDF/TXT/MD initially, enforce configured size/page limits, calculate SHA-256, and quarantine until extraction/index counts reconcile. Duplicate content follows explicit version workflow. A new version becomes effective only after publish; superseded versions remain for history/citation.

## Retrieval pipeline

1. Normalize query, screen injection patterns, and derive document predicate from the JWT principal.
2. Lookup the optional exact-answer cache keyed by normalized query, authorization-scope hash, corpus/config/prompt fingerprint. Semantic caching is deferred until the core POC is measured.
3. Embed query; retrieve **top 10** filtered BM25 and **top 10** Chroma hits.
4. Fuse with RRF. Cross-encoder reranking of the fused set (normally top 20) is optional and remains disabled for the initial POC until measured RAM headroom justifies it.
5. Select **top 3** under the initial **2,048-token** context budget, retaining title/version/effective date/locator IDs.
6. Generate with evidence marked untrusted, validate claims/citations, redact prohibited content, and cite or abstain.

## Recovery and quality controls

- Compare SQLite published chunk checksum/manifest with Chroma at startup and after ingestion. On mismatch, mark degraded and serve authorized BM25/SQLite fallback while rebuilding.
- Effective date/version is authoritative for policy conflicts. If equally active evidence conflicts, return conflict/clarification—not a blended rule.
- Low relevance, missing citations, unrelated answer, or grounding failure returns `insufficient_context` and a safe escalation path.
- Publish/archive, ACL changes, model/prompt/ranking changes invalidate fingerprinted cache entries. Cache is never shared across permission scopes.