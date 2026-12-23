# REST API Design

Base path: `/api/v1`; JSON; bearer JWT except health/login. Lists return `items`, `next_cursor`, `limit` (default 25, max 100). Writes require `Idempotency-Key` and return resource/version.

| Area | Methods and paths | Permission / record rule |
|---|---|---|
| Auth | `POST /auth/login`, `/auth/refresh`, `/auth/logout`; `GET /auth/sessions`; `DELETE /auth/sessions/{id}` | login rate-limited; own sessions |
| Employees | `GET /employees/me`; `GET/PATCH /employees/{id}`; `GET /employees/{id}/reports` | self, HR, or authorized manager chain |
| Departments | `GET /departments`; `POST/PATCH /departments/{id}` | configured read; HR/admin manage |
| Leave | `GET /leave/types`, `/leave/balances/me`, `/leave/requests`; `POST /leave/requests`; `POST /leave/requests/{id}/cancel`; `POST /leave/requests/{id}/approve|reject` | self, team approver, or HR plus state checks |
| Salary | `GET /employees/me/salary`; `GET /employees/{id}/salary` | own or explicit `salary.read.any` |
| IT tickets | `GET/POST /it/tickets`; `GET/PATCH /it/tickets/{id}`; `POST /it/tickets/{id}/comments` | owner or authorized support/assignment scope |
| Notifications | `GET /notifications`; `POST /notifications/{id}/read` | recipient only |
| Documents | `GET/POST /documents`; `GET /documents/{id}`; `POST /documents/{id}/versions|publish|archive` | document-domain/ACL permission |
| Chat | `POST /chat/sessions`; `GET /chat/sessions`; `GET /chat/sessions/{id}/messages`; `POST /chat/sessions/{id}/messages` | owner; monitoring trace is separately restricted |
| Agent runs | `GET /agent-executions`, `GET /agent-executions/{id}` | own redacted history or monitoring permission |
| Admin | users, roles, permissions, configurations, models | dedicated permissions; no implied salary access |
| Audit/security | `GET /audit-logs`, `GET /security-events` | explicit audit/security read, redacted/filterable |
| Monitoring/evaluation | `GET /monitoring/health|metrics|traces`; `GET/POST /evaluation/datasets|runs` | monitoring/evaluation permissions |
| Health | `GET /health/live`, `/health/ready` | local status only, no sensitive diagnostics |

## Representative schemas

```json
// POST /leave/requests
{"leave_type_code":"ANNUAL","start_date":"2027-01-10","end_date":"2027-01-12","reason":"Family travel"}
// 201
{"id":"uuid","status":"PENDING","requested_minutes":1440,"version":1,"request_id":"uuid"}
```

```json
// POST /chat/sessions/{id}/messages
{"message":"What is the annual leave policy?"}
// 200
{"message_id":"uuid","route":"knowledge","answer":"...","citations":[{"document_id":"uuid","version":3,"title":"Leave Policy","locator":"p. 4"}],"status":"grounded","request_id":"uuid"}
```

All routes use strict Pydantic validation, request correlation, JWT-derived principal, policy check, redacted logging, and the stable error envelope defined in `07_low_level_design.md`. Uploads enforce MIME allowlist, byte/page limits, quarantine, and hash validation. REST is the user boundary; MCP is internal agent integration and never bypasses REST-equivalent authorization.