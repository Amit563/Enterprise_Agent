# Phase 5 Business Application Architecture

## Approved business policy

- Pending leave reserves `pending_minutes`; approval transfers the reservation to `used_minutes`; rejection and pending cancellation release it.
- `DEPARTMENT_MANAGE` and `LEAVE_APPROVE_ANY` are granted only to HR.
- `TICKET_MANAGE_ASSIGNED` is granted only to ADMIN for this POC. It is assignment scoped: the unassigned queue is minimal, self-assignment is conditional/atomic, and full detail requires requester or assignee ownership.
- HR and ADMIN do not receive other-employee salary access. A future production implementation should introduce a dedicated IT support role or finer-grained assignment grants.

## Layers

`/api/v1` routes validate input and derive a Phase 4 `Principal`; reusable services apply business state transitions, resource checks, idempotency, audit entries, notifications, and a short SQLite transaction. The React portal is presentation only. Future MCP tools must call the same services rather than duplicating workflow rules.

## Persistence and safety

No migration was introduced. The application remains at `c4f9d7e2a1b0` and 16 application tables. Write operations use `idempotency_records` scoped to user and operation. Leave and ticket transitions use optimistic conditional updates suitable for SQLite's single-writer model. Audit metadata excludes passwords, tokens, refresh hashes, and salary values.

## Native leave correction

On December 24, 2026, after explicit approval and an online SQLite backup, 30 native balance rows were reconciled from existing requests: `used_minutes` was recalculated from `APPROVED` requests and `pending_minutes` from `PENDING` requests. Allocation, requests, accounts, passwords, schema, and roles were not changed. The correction completed with SQLite integrity `ok`, zero foreign-key violations, and zero remaining reservation inconsistencies.