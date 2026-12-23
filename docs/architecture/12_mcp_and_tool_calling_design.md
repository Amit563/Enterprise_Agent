# MCP and Tool Calling Design

## One local server and trusted identity

One local Python MCP server uses stdio launched by the backend (loopback HTTP only if justified later). It organizes the required tool contracts into `hr`, `it`, and `notification` groups internally while retaining the specified public method names below. This satisfies the MCP demonstration goal without three processes. The API MCP client creates a short-lived signed execution envelope with principal/user/session/request IDs, permissions-snapshot hash, intended tool, expiry, nonce and idempotency key. The server verifies it and resolves current authorization through shared service/repositories. It never accepts LLM-supplied employee identity, role, manager or permission.

## Common policy

Inputs are strict JSON Schema/Pydantic and outputs have `status`, `data?`, `error_code?`, `request_id`. Read timeout is 5 seconds and write timeout 10 seconds. Retry safe reads at most twice with backoff. Writes require an idempotency key, audit and tool-execution trace, and are never blindly retried after an uncertain commit. `approve_leave` and `reject_leave` need explicit authenticated manager/HR UI submission; an LLM may summarize but cannot autonomously approve.

| Tool group / required tool name | Input | Output | Permission and record rule | Key validation/error/idempotency |
|---|---|---|---|---|
| `hr / get_employee_profile` | `employee_id?` | safe profile | self/team/HR scope | default self; non-disclosing denial; read retry |
| `hr / get_leave_balance` | `employee_id?`, `year?` | minute balances | self/team/HR | year validation; read retry |
| `hr / apply_leave` | type, start/end, reason, key | request/status/version | `leave.apply.self`, actor self | overlap/balance/policy; replay returns original |
| `hr / cancel_leave` | request ID, key | cancelled request | owner/HR, cancellable state | re-read/version; 409 invalid state |
| `hr / get_leave_status` | request ID | request/history | owner/team approver/HR | read retry |
| `hr / approve_leave` | request ID, reason, key | approved request | team manager chain/HR | pending/no-self approval/human action |
| `hr / reject_leave` | request ID, reason, key | rejected request | same as approve | reason required/human action |
| `hr / get_own_salary` | none | current salary | `salary.read.self` | audit high sensitivity, redacted logs |
| `it / create_it_ticket` | title, description, category, priority, key | ticket/status | `ticket.create.self` | enum/content limits; replay returns original |
| `it / get_ticket_status` | ticket ID | safe ticket view | owner/assignee/support scope | non-disclosing not-found; read retry |
| `it / update_it_ticket` | ticket ID, fields, key | ticket/version | owner limited; support/assignee broader | transition/field matrix; 409 conflict |
| `notification / send_notification` | recipient/type/title/body/source/key | notification ID | permitted service/admin source | recipient/source validation; anti-spam; idem |
| `notification / get_notifications` | cursor/limit/unread | paginated inbox | recipient only | limit bound; read retry |

Tool failures use `AUTHZ_DENIED`, `NOT_FOUND`, `VALIDATION_FAILED`, `CONFLICT`, `DEPENDENCY_TIMEOUT`, or `IDEMPOTENCY_MISMATCH`. The agent turns them into safe prose but never claims success. Each invocation appends redacted audit and tool execution records.