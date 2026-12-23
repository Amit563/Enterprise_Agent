# AI Security and Threat Model

## Defense in depth

- JWT verification, Argon2id, RBAC and record predicates are decisive controls.
- Strict Pydantic schemas, SQLAlchemy parameterization, content-length limits and MIME/hash upload validation protect APIs/data.
- Prompt-injection classifiers/rules label user/document text as untrusted, isolate it from system instructions, constrain tool allowlists, validate tool arguments, and require citations/grounding.
- Presidio plus custom recognizers scans ingress/egress high-risk content; redact/deny based on data policy. It is not a substitute for authorization.
- Cache keys include authorization scope/fingerprint; logs/traces redact tokens, passwords, salary values and confidential chunks.
- Loopback binding, secret files with ACLs, dependency pinning, audit events, rate limiting and security-event response complete the baseline.

## Threat model

| Attack | Impact | Mitigation | Remaining risk |
|---|---|---|---|
| Credential stuffing/password theft | account takeover | Argon2id, rate limits, generic login errors, session revocation, local secret ACLs | no MFA/SSO in POC |
| JWT tamper/replay | privilege abuse | signed short-lived tokens, issuer/audience/JTI/version checks, refresh rotation | endpoint malware can steal active token |
| IDOR (changing IDs) | peer salary/leave/ticket exposure | record predicate in every service/repository; non-disclosing error | implementation defects require tests |
| SQL injection | data corruption/exfiltration | SQLAlchemy parameters, allowlisted sort/filter fields, schema validation | unsafe future raw SQL |
| Direct prompt injection | tool/data misuse | untrusted-text boundary, intent/tool allowlist, backend authz, output check | social-engineering/ambiguous text |
| Indirect document injection | poisoned RAG instructions | document approval, scanning, metadata ACL, system instruction isolation, retrieve-as-data | malicious factual content remains possible |
| Jailbreak | policy circumvention | input signals, bounded prompts/output schema, no model authority | imperfect detection |
| Unauthorized MCP call | business write | signed envelope, local transport, server-side reauthorization, idempotency/audit | local process compromise |
| Cache cross-user leak | confidential response leak | scope hash and ACL/corpus fingerprint, invalidate on ACL change | cache bugs require isolation tests |
| Malicious upload/OCR abuse | resource/code/data attack | allowlist, size/page caps, quarantine, no execution, bounded workers | parser vulnerabilities |
| PII/log leakage | privacy breach | minimization/redaction, secret filters, restricted files, test scans | detector false negatives |
| DoS/model exhaustion | unavailable application | rate/concurrency limits, one LLM semaphore, timeouts, circuit/degraded replies | local CPU is inherently limited |

## Security event response

On suspicious injection, authz denial burst, rate violation, token anomaly, upload rejection or tool-envelope failure: append a redacted security-classified `audit_logs` record and structured local log, correlate request/session, deny or degrade safely, expose only authorized dashboard details, and support local admin investigation. A separate `security_events` table is a deferred extension. No automatic punitive account action occurs in the POC.