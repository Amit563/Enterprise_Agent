# Business Requirements

## Stakeholders
| Stakeholder | Need | Success signal |
|---|---|---|
| Employee | self-service answers and requests without exposing peers' data | accurate citations; own records only |
| Manager | team leave visibility and approval decisions | only current authorized reports; auditable decision |
| HR | maintain employee/leave/policy records | controlled changes and policy version lifecycle |
| IT support | intake, troubleshooting and status communication | ticket ownership/assignment controls |
| Admin | operate the POC safely | health/config/audit visibility without blanket HR access |

## Business rules
1. A leave request is for the authenticated employee unless a narrowly authorized HR workflow explicitly acts on another employee.
2. Only the assigned/current manager (or permitted HR delegate) may approve/reject a pending team leave request. Decision creates an immutable approval record.
3. Leave balance is calculated/validated inside the HR service; client and LLM values are never trusted.
4. Employees see only their salary. HR salary access requires an explicit salary permission; admin role alone does not confer it.
5. Employees can see/update only their authorized IT tickets; support staff/administrators require a dedicated ticket permission and assignment/department rule.
6. Every business write has an idempotency key, audit event, actor identity, request ID, and result status.
7. Policy answers must cite currently effective, authorized document versions. If evidence is insufficient or conflict is unresolved, the assistant says so and links the relevant policy records rather than inventing a rule.
8. Notifications are internal records, not email/SMS delivery.

## Priority classification
- **Must:** authentication; RBAC + record filters; policy RAG/citations; leave and ticket workflows; local MCP; audit trail; synthetic data; evaluation.
- **Should after core demonstration:** semantic cache, local OpenTelemetry traces, admin/evaluation dashboards, cross-encoder reranking, targeted Presidio NLP, optional local RAGAS.
- **Could after POC:** SSO, attachment malware scanner, calendar integration, multilingual retrieval, multi-user deployment.

## Regulatory posture
This is not a production HR system and makes no compliance certification claim. Nevertheless, the design uses confidentiality, access logging, purpose limitation, retention, and redaction controls because it handles synthetic representations of personal and salary-like data.