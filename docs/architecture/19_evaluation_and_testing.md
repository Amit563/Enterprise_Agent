# Evaluation and Testing

## Deterministic evaluation first

| Area | Metrics / POC acceptance criteria |
|---|---|
| RAG | context precision/recall, answer correctness, faithfulness, relevancy, citation accuracy, hallucination and unknown handling; target >=90% citation accuracy and unknown handling on 200 held-out synthetic cases |
| Intent | macro-F1 >=85% on held-out 2,000-sample split, with per-class confusion review |
| Agent | route/tool selection/argument accuracy, completion, duplicate prevention, approval correctness; 100% rejection of unauthorized/invalid state test cases |
| API/security | unit/integration/API/auth/authz/security regression tests; 100% protected route denial without valid scope |
| Performance | Locust local scenarios; record p50/p95/error/resource results, no unverified performance claim; one LLM concurrent |

## Test layers

1. Unit tests: policies, date/balance/state machines, cache keys, prompt/citation parsers, PII redaction helpers.
2. Repository/migration tests: constraints, FK/WAL behavior, transaction rollback/idempotency.
3. API integration: JWT, RBAC/IDOR, error schemas, pagination/upload limits.
4. MCP contract tests: signed identity rejection, schemas/timeouts/audit/idempotency.
5. RAG tests: ACL filtering, version precedence, duplicates, index reconciliation, golden citations/abstention.
6. Graph tests: route bounds, loop prevention, tool allowlist, failure/degraded paths.
7. E2E browser tests: critical employee/manager/HR/admin journeys.
8. Security/load: injection corpus, PII corpus, dependency failure, Locust low concurrency/resource observation.

## Optional local LLM evaluation

Local RAGAS may be used only after deterministic scoring; it is optional because small-model judging can be unreliable and resource-intensive. It must be labeled as heuristic, versioned, and never represented as ground truth or dependent on paid APIs.

## Completion evidence

CI (later GitHub Actions) runs lint/type/test subsets; local reports capture dataset/config/model/prompt hashes, test environment, pass/fail, latency and known exclusions. No evaluation result exists in Phase 1.