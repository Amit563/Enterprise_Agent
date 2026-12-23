# Authentication and RBAC

## Authentication

Passwords use Argon2id with per-password salts and conservative parameters calibrated on the target laptop. Login is rate-limited and audited. Access JWTs are short-lived (initial target 15 minutes), include `sub`, session/JTI, token version, issued/expiry, audience and issuer; refresh tokens are opaque, hashed at rest, rotated, and revocable. Verify signature/issuer/audience/expiry/token version on every request. Store keys outside the repository with restrictive Windows ACLs.

## Permission matrix

| Capability | Employee | Manager | HR | Admin |
|---|---:|---:|---:|---:|
| Own profile/salary/leave/tickets/notifications | yes | yes | yes | yes if own | 
| Policy chat | yes | yes | yes | yes |
| Team profiles/leave requests | no | authorized direct/assigned reports | organization per HR permission | no by role alone |
| Apply/cancel own leave | yes | yes | yes | yes if own |
| Approve/reject leave | no | eligible reports only | with leave approval permission | no by role alone |
| Manage employees/leave types/policies | no | no | explicit HR permissions | only delegated config, not HR records by default |
| Salary of another employee | no | no | only `salary.read.any` | no by role alone |
| Create/view own tickets | yes | yes | yes | yes |
| View/update support tickets | no | no | no unless support role grant | explicit ticket-support permission/assignment |
| User/role/model/config management | no | no | no | explicit admin permissions |
| Audit/security/monitoring/evaluation views | own limited chat only | own limited | scoped | explicit dedicated permissions |

## Permission codes and record predicates

Examples: `employee.read.self`, `employee.read.team`, `employee.manage`, `salary.read.self`, `salary.read.any`, `leave.apply.self`, `leave.read.team`, `leave.approve.team`, `ticket.create.self`, `ticket.read.assigned`, `ticket.update.assigned`, `document.publish.hr`, `audit.read`, `security.read`, `admin.users.manage`, `ai.config.manage`.

For the lightweight initial POC, the four fixed roles are a validated `users.role_code` value and their permission mapping is versioned application configuration. This avoids four RBAC administration tables before they are needed, but does not remove server-side permission checks. `roles`, `user_roles`, `permissions`, and `role_permissions` are a documented extension when multiple role assignments or runtime permission administration is demonstrated as necessary.

Record policy is conjunctive with permission: employee ID equality for self; recursive/validated manager-chain membership for team; department/assignment predicate for support; document classification/domain ACL predicate for RAG. A manager relationship is evaluated at decision time, never inferred by model output. Role changes increment token version or permission revision to invalidate stale claims.

## Authorization flow

```mermaid
sequenceDiagram
 participant B as Browser
 participant A as API
 participant P as Policy engine
 participant S as Service/Repository
 B->>A: JWT + request
 A->>A: verify token, derive Principal
 A->>P: permission + resource + action
 P->>S: authorized scope predicate
 S-->>P: record/state facts
 P-->>A: allow or deny
 A-->>B: redacted result or 403/404
```

UI navigation is only a convenience. Every REST route, graph node, MCP call and repository mutation repeats authorization. Admin is deliberately operational, not omniscient.