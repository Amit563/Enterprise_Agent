# Functional Requirements

## FR-01 Identity and sessions
Users sign in with username/password. The API issues short-lived access JWTs and rotating/revocable refresh tokens. Login, logout, password reset (local admin-issued POC flow), session listing, and token revocation are audited.

## FR-02 Policy knowledge
The Knowledge Agent accepts a question, classifies it deterministically where possible, retrieves only authorized HR/IT documents, fuses BM25 and dense hits, reranks, produces citations, and returns `insufficient_context` rather than unsupported policy claims.

## FR-03 Employee self-service
Authenticated employees can view their profile, authorized own salary, leave balances/requests, own tickets, and notifications. They can create/cancel eligible leave requests and create/update eligible tickets.

## FR-04 Manager workflow
Managers can list only active direct/authorized reports, view their pending requests, and approve/reject eligible pending requests with a reason. The system rejects stale, self-approval, duplicate, and unauthorized decisions.

## FR-05 HR workflow
HR users can maintain employee/leave/policy records subject to explicit permissions. HR can access salary only when the role assignment includes `salary.read.any`; this permission is intentionally separate from broad HR record administration.

## FR-06 IT workflow
The IT Support Agent supports troubleshooting retrieval plus ticket create/status/update calls. Ticket updates enforce caller ownership, assignment, support role, and permitted state transitions.

## FR-07 Chat and execution trace
Chat sessions/messages persist user-visible conversation history under ownership rules. Each agent/tool route creates execution records with timing, versions, result codes, and redacted diagnostics.

## FR-08 Documents
Authorized HR/admin users can upload, version, publish, supersede, archive, and inspect policy documents. Ingestion is asynchronous/bounded in a later implementation. Every chunk carries document/version/classification/ACL metadata.

## FR-09 Administration and evaluation
Authorized administrators manage user-role assignments, safe configuration, model/prompt versions, health views, and authorized audit records. Evaluation datasets/runs are versioned and cannot expose raw passwords, JWTs, or salary values in logs.

## FR-10 Failure behavior
All endpoints return a stable error envelope; tool failure must not claim action success. Retry behavior is read-safe and idempotency-aware. A degraded chat response identifies unavailable capability and gives a safe next action.