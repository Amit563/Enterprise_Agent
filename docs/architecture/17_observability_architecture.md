# Observability Architecture

## Local telemetry design

Structured JSON Python logs are mandatory and remain local: console for development and rotating protected files for the POC. OpenTelemetry traces/metrics and a local OTLP-compatible collector are optional later additions. Every request has a generated/accepted request ID and correlated session/user pseudonym; initial agent/tool correlation IDs live in logs and audit metadata until separate execution tables are justified.

## Signals

| Signal | Fields / safeguards |
|---|---|
| HTTP trace | route/method/status/latency/request ID; no body/token |
| Agent trace | route, intent/confidence, graph node, model/prompt/config version, duration, redacted result; structured log initially, OTel optionally later |
| RAG trace | candidate counts, filter count, RRF/rerank latency, selected document/version IDs, grounding outcome; no full confidential chunks |
| Tool trace | tool, authorization decision code, input hash, result/error, latency, idempotency outcome |
| Metrics | request/error rate, p50/p95 latency, LLM duration/tokens, cache hit rate, task completion, hallucination flag, authz denials, CPU/RAM, queue depth |
| Security/audit | actor pseudonym, action/resource/outcome, request ID, redacted evidence |

## Dashboards and alerts

Local monitoring dashboard presents health, dependency readiness, cache hit rate, model queue, CPU/RAM, error/authz-denial trends, retrieval/LLM latency, completion rate, prompt/model versions, and evaluation run results. Local alerts are log events/dashboard badges for RAM threshold, repeated failures, index mismatch, anomalous denials, or grounding failure rate—not paid paging integrations.

## Log policy

Use central redaction filters before emission. Never log passwords, JWTs/refresh tokens, raw salary values, full confidential policy chunks, or unredacted PII payloads. Retain operational logs 30 days and audit/security logs one year as POC targets, subject to disk budget and explicit purge jobs. Trace sampling defaults to errors plus a bounded sample; business writes always receive audit metadata.