# Risk and Resource Assessment

## Verified environment facts

Inspection on 2026-12-23 found an empty non-Git workspace at `c:\Users\amit563\ORG\Enterprise_agent`, Windows 11 IoT Enterprise LTSC 64-bit, approximately 7.81 GiB RAM, Intel i5-1035G1 (4 cores/8 logical), Python 3.11.8, Node 24.16.0, npm 11.13.0, Git 2.54.0, and ample free local disk. No project configuration or source files were present.

## Estimates and risks

| Risk | Likelihood / impact | Mitigation / gate |
|---|---|---|
| CPU/RAM exhaustion | high/high | one LLM, lazy models, serialized ingestion, monitor RSS; benchmark before feature expansion |
| Slow Qwen responses | high/medium | short context/output, cache/static routing, clear UI progress/degraded state |
| SQLite contention | medium/medium | short writes/WAL/idempotency; avoid long transactions; POC low concurrency |
| RAG wrong/conflicting answer | medium/high | ACL filters, citations, threshold/abstain, version precedence, golden evaluation |
| RBAC/IDOR defect | medium/high | centralized policy, repository scope, negative tests for every resource |
| Prompt/tool abuse | medium/high | trusted envelope, allowlists, server authz, injection tests, no autonomous approval |
| Licensing/distribution concern | medium/medium | confirm PyMuPDF/model licenses before distribution; retain documented alternatives only after decision |
| Local secrets/log exposure | medium/high | ACLs, redaction tests, no secrets in source/logs |
| Scope creep / over-engineering | high/medium | 20-phase gates, one MCP server, 15-table core, small seed, explicit optional backlog |

## Capacity gate

Before enabling any optional reranker, semantic cache, Presidio NLP, OTel collector, or larger dataset, Phase 2+ must measure idle/peak RAM, CPU, latency and swap behavior on this exact laptop. If resources are insufficient, prioritize authentication, authorization, deterministic workflows and basic BM25/vector retrieval rather than adding infrastructure, hardware, cloud services, or complexity.