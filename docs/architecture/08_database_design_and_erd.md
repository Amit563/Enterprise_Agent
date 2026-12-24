# Database Design and ERD

## SQLite operations

- Set `PRAGMA foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`, and `synchronous=NORMAL` per connection; use `FULL` during critical durability validation.
- SQLite permits many readers but one writer. Use short transactions; never run LLM/network work inside them. Bounded jitter retry is only for safe busy failures.
- Mutable rows have `created_at`, `updated_at`, and meaningful `version` optimistic-lock fields. Audit/security/execution rows are append-only.
- Back up using SQLite online backup API after pausing writes or a consistent checkpoint. Restore SQLite first; rebuild/validate Chroma from published chunks and manifest.

## POC core: 16 essential tables

Phase 3 established 15 essential tables. On December 24, 2026, the approved Phase 4 extension added the sixteenth table, `auth_sessions`, through Alembic revision `c4f9d7e2a1b0`. Authorization is not weakened: roles map to a versioned, code-defined permission registry while all record predicates remain service-enforced. Deferred tables remain extension points.

| Table | Columns | Constraints, indexes, access, retention |
|---|---|---|
| `users` | `id UUID PK`, username, password_hash, `role_code`, is_active, token_version, timestamps | unique username; `role_code` is a validated fixed POC enum (`EMPLOYEE`, `MANAGER`, `HR`, `ADMIN`) mapped to a versioned code-defined permission registry; password hash never exposed; role changes audited |
| `auth_sessions` | credential-row ID, stable logical `session_id`, `family_id`, user FK, SHA-256 refresh-token hash, parent/replacement links, rolling/absolute expiry, revocation/use/version/source-fingerprint metadata, timestamps | raw refresh tokens are never persisted; unique hash; user/family status indexes; rotated credential rows remain through absolute family expiry for reuse detection; a replacement uses the same logical session ID |
| `departments` | ID, code, name, manager_employee_id FK, active, timestamps | unique code/name; HR manages |
| `employees` | ID, user_id FK nullable, employee_number, department_id, manager_id self-FK, name/email/title/status/dates/version | unique employee number/email/user; indexes department/manager/status; self/team/HR scopes |
| `employee_salaries` | ID, employee_id FK, amount_cents, currency, effective dates, is_current | amount/date checks; unique employee/effective start; own or explicit salary permission; restricted logs |
| `leave_types` | ID, code, name, annual_entitlement_minutes, active | unique code; HR manages |
| `leave_balances` | ID, employee/type FKs, year, allocated/used/pending minutes, version | unique employee/type/year; nonnegative checks; own/team/HR scope |
| `leave_requests` | ID, employee/type FKs, dates, minutes, reason, status, `decision_by_employee_id?`, `decision_reason?`, submitted/decided/cancelled timestamps, version | indexes employee/status/date; state/date/overlap checks; owner/team/HR scope; approval history is retained in audit logs initially |
| `it_tickets` | ID, ticket_number, requester/assignee/department FKs, category/priority/status/title/description/timestamps/version | unique ticket number; requester/assignee/status indexes; owner/support scope |
| `notifications` | ID, recipient user FK, type/title/body/source/read_at/timestamps | recipient/read/time index; recipient scope and expiry |
| `documents` | ID, document_key, title, domain/classification/owner department/status/timestamps | unique key; document ACL and lifecycle controls |
| `document_chunks` | ID, document FK, ordinal, text, token count/hash, page/locator, metadata JSON | unique document/ordinal and document/text hash; initial POC stores one active document content stream; rebuild source |
| `chat_sessions` | ID, user FK, title, timestamps/closed_at | owner scope; expirable conversation history |
| `chat_messages` | ID, session FK, sender, content_redacted, content_hash, citations JSON, timestamps | session/time index; owner scope |
| `audit_logs` | ID, actor/action/resource/outcome, request ID, metadata redacted, timestamp | append-only/indexed; includes initial security/tool/approval trail; explicit audit permission |
| `idempotency_records` | ID, actor/endpoint/key/request hash/response reference/status/expiry | unique actor/endpoint/key; mismatch is 409; protects all writes |

## Deferred extension tables

Add only when a demonstrated requirement needs them: `roles`, `user_roles`, `permissions`, `role_permissions` (runtime-customizable RBAC), `leave_approvals` (multi-step approval history), `ticket_comments`, `document_versions` (multiple active historical versions), `agent_executions`, `tool_executions`, `security_events`, `cache_metadata`, `evaluation_datasets`, `evaluation_runs`, and `model_configurations`. Until then, essential audit fields are captured in `audit_logs`, safe configuration remains versioned file/config data, and document version is metadata on `documents`.

## ER diagram

```mermaid
erDiagram
 USERS o|--o| EMPLOYEES : maps
 USERS ||--o{ AUTH_SESSIONS : authenticates
 AUTH_SESSIONS o|--o| AUTH_SESSIONS : rotates
 DEPARTMENTS ||--o{ EMPLOYEES : contains
 EMPLOYEES o|--o{ EMPLOYEES : manages
 EMPLOYEES ||--o{ EMPLOYEE_SALARIES : has
 EMPLOYEES ||--o{ LEAVE_BALANCES : owns
 LEAVE_TYPES ||--o{ LEAVE_BALANCES : defines
 EMPLOYEES ||--o{ LEAVE_REQUESTS : submits
 LEAVE_TYPES ||--o{ LEAVE_REQUESTS : categorizes
 EMPLOYEES ||--o{ IT_TICKETS : requests
 USERS ||--o{ NOTIFICATIONS : receives
 DOCUMENTS ||--o{ DOCUMENT_CHUNKS : chunks
 USERS ||--o{ CHAT_SESSIONS : owns
 CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains
```

SQLite lacks native RLS, so every repository read/write takes a `Principal` or authorized scope. Schema constraints are a second defense, not a substitute for service authorization.