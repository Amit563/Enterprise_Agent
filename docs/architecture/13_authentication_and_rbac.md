# Authentication and RBAC

## Authentication

Passwords use Argon2id with per-password salts. Login is audited and rate-limited by both account identifier and direct peer source through a bounded in-memory limiter; state resets on application restart and is not distributed or persistent lockout. Argon2 work is bounded to two concurrent operations for the single-process localhost POC.

Access JWTs are short-lived (15 minutes), include `sub`, stable logical `sid`, `jti`, token version, issued/not-before/expiry, audience and issuer. Each refresh credential is a cryptographically random 48-byte token-url-safe value (at least 256 bits of entropy) whose SHA-256 hash only is stored in `auth_sessions`. Refresh rotates transactionally: a successor credential row is added in the same family and logical session, and an optimistic conditional update marks the predecessor replaced. Reuse of a replaced credential revokes its entire family. Concurrent refresh cannot create two accepted successors because only one predecessor version/update wins. Rotation never extends the absolute family expiration (default seven days). Logout revokes every credential row sharing the logical session ID. Password change, role change, and deactivation increment `users.token_version` and revoke all user sessions. Expired rows are deleted only after absolute expiry, retaining rotated rows long enough for reuse detection.

The browser retains access tokens in memory only. The refresh token is HttpOnly, path-restricted, and configured `SameSite`; a separate CSRF cookie/header match is required for refresh, logout, and password change. Production validation requires a configured 256-bit secret and secure cookies; no fallback secret exists.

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

Record policy is conjunctive with permission: employee ID equality for self; recursive/validated manager-chain membership for team; department/assignment predicate for support; document classification/domain ACL predicate for RAG. A manager relationship is evaluated at decision time, never inferred by model output. Each protected request verifies JWT signature/issuer/audience/expiry, user activity, token version, and active logical session. Role changes increment token version and revoke sessions to invalidate stale claims.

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