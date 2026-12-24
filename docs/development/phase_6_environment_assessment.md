# Phase 6 Environment Assessment

## Baseline and preservation checks

Approved baseline: `main` and `origin/main` at `c141f9fc937f170df4880d4cc79c29ae616d4cde`, with a clean tree before Phase 6 edits. No Git history, remote, commit, push, pull, fetch, reset, or amend operation was performed.

Read-only native database verification passed before implementation:

| Check | Result |
| --- | --- |
| SQLite integrity | `ok` |
| Foreign-key violations | `0` |
| Application tables | `16` (`17` including Alembic metadata) |
| Alembic revision | `c4f9d7e2a1b0` |
| Native inactive users | `30` |
| Native active users | `0` |
| Native password hashes | `0` |
| Leave accounting mismatches using `leave_requests.requested_minutes` | `0` |
| Native `chat_sessions` rows | `0` |
| Native `chat_messages` rows | `0` |

## Initial software baseline

The pre-change suite passed: `pip check`, Ruff, 55 Pytest tests, ESLint, TypeScript, 11 Vitest tests, Prettier, production build, and 7 Playwright tests.

Phase 6 adds `langchain-core==1.9.6` and `langchain-ollama==1.2.0` to the Python environment and dependency manifest. `pip check` passed after installation. The dependency package named `ollama==0.6.5` is a Python client transitive dependency; it is not the Ollama Windows runtime and does not download a model.

## Hardware and safety assessment

Observed hardware: Intel Core i5-1035G1 (4 physical / 8 logical cores), 7.81 GiB total RAM, and approximately 113.61 GiB free disk. At the latest pre-runtime inspection only 1.59 GiB RAM was available, below the approved 3 GiB target. Memory Compression, Microsoft Defender, several VS Code processes, Chrome, ChatGPT, WSL, and Docker Desktop were observed; no process was terminated automatically and security/virtual-memory settings were not changed.

Therefore official Ollama installation, `ollama pull qwen2.5:1.5b`, model loading, inference, benchmarks, and real-model browser verification are deferred. No Ollama runtime, model, alternate model, cloud model, or paid service has been installed or used.

## Approved model metadata pending local verification

The official model listing reports `qwen2.5:1.5b` as 986 MB, 1.54B parameters, Q4_K_M quantization, Apache-2.0 licensed, and a published digest prefix of `65ec06548149`. These are source-listing values only; the exact local digest, size, runtime memory, CPU performance, and license artifact remain unverified until the approved model pull occurs.