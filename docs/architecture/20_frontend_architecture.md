# Frontend Architecture

## Pages and access

| Page | Main components | API scope |
|---|---|---|
| Login | credential form, rate-limit/error state | auth |
| Employee dashboard | summary cards, shortcuts, notifications | self data |
| AI chat | session sidebar, messages, citations, status/degraded panel | chat/sessions |
| Profile | profile and separately protected salary card | employees/me, salary self |
| Leave management | balances, request/cancel form, history | leave self |
| Manager approvals | team filter, request decision modal | authorized team leave |
| IT support | create ticket, ticket list/detail/comments | own/authorized tickets |
| Notification center | inbox/read state | notifications |
| HR dashboard | employee/leave/policy management | explicit HR permissions |
| Document management | version/upload/publish lifecycle | document permissions |
| Admin dashboard | user/role/config/health entry points | admin permissions |
| AI monitoring | traces, resource/quality charts | monitoring permission |
| Evaluation | datasets/runs/reports | evaluation permission |
| Security audit | audit/security filters/export-safe view | audit/security permission |

## Component and data strategy

Use React TypeScript feature folders with shared layout, route guards, accessible form controls, API client, query cache and error boundary. A server-derived `/me` capability payload controls navigation/rendering, but APIs remain authoritative. Store access token in memory where feasible; refresh handling avoids logging tokens. Use generated/hand-maintained typed API DTOs matching Pydantic contracts. Mutations attach idempotency keys and invalidate only appropriate query keys.

## UX failures

Show loading, empty, forbidden, expired-session, validation, conflict, rate-limit, and dependency-degraded states. Chat displays citations with title/version/locator and distinguishes grounded answer, insufficient context and unavailable service. Never expose stack traces, raw tool payloads, permission details, or sensitive audit data in browser messages.