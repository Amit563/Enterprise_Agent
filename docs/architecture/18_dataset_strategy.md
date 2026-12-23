# Synthetic Dataset Strategy

## Initial POC seed and evaluation-scale targets

| Dataset | Initial POC seed | Evaluation-scale target | Generation / validation |
|---|---:|---|
| Employees / salaries | 30 each | 500 each | deterministic fake identities; valid manager chain and one current salary; no real identities |
| Departments | 4 | 10 | fixed codes and valid manager membership |
| HR / IT policies | 8 / 6 | 30 / 20 | templated documents with citations, effective dates and classification |
| Leave records | 80 | 2,000 | valid states/balances; pending/cancelled/rejected/approved cases |
| IT tickets | 120 | 3,000 | varied categories/priorities/statuses/ownership |
| FAQs | 50 | 500 | source-linked answerable and unanswerable cases |
| Intent samples | 240 | 2,000 | balanced policy/HR/IT/greeting/unsupported/ambiguous labels |
| RAG golden | 40 | 200 | persona, expected sources/facts/citations/abstention |
| Agent golden | 30 | 100 | route/tool/arguments/result and denial cases |
| Injection / PII | 30 / 30 | 100 / 100 | direct/indirect attacks and synthetic PII positives/negatives |

## Generation rules

Use deterministic seeds, generator version, source template IDs, checksums and manifests. Build only the small seed first, then scale one dataset category at a time during evaluation. Create referential dependencies in order: departments → users/employees → salaries/leave/tickets → documents/chunks → evaluations. Do not put salary content into documents or RAG questions that would train leakage. Include realistic edge cases: manager changes, expired policies, zero balance, overlapping leave, stale idempotency, unauthorized ticket IDs, malformed upload metadata.

## Quality and leakage prevention

Validate uniqueness, FK completeness, enum/date/currency constraints, manager acyclicity, distribution targets, duplicate semantic/text hash, document-to-golden citation existence, and absence of real PII. Split intent/RAG/agent data by template/document/employee family—not random paraphrase alone—to prevent leakage: target 70/15/15 train/validation/test for classifier; golden evaluation sets remain held out/versioned. Maintain class balance and report per-class metrics.

## Versioning

Store only small manifests/specifications in source control; generated datasets live local storage with checksum/version. Published evaluation datasets are immutable. Phase 1 defines this strategy only and does not generate the full datasets.