# Project Overview

## Product statement
**Company AI** is a browser-based, localhost enterprise assistant for synthetic company data. It starts with a small representative employee dataset and can scale toward the earlier 500-employee evaluation target only after the core POC is stable. Employees can obtain policy answers with citations, manage leave, obtain authorized salary information, create/track IT tickets, and see notifications. Managers, HR staff, and administrators receive only the additional actions and records specifically permitted to them.

## POC outcomes
- Demonstrate a secure local RAG pipeline over versioned HR/IT policy documents.
- Demonstrate exactly three core AI agents: Knowledge, HR, and IT Support.
- Demonstrate MCP-mediated local tools backed by mock business services and SQLite.
- Demonstrate deterministic controls around the non-deterministic LLM.
- Produce reproducible synthetic datasets, traces, evaluation datasets, and test evidence in later phases.

## In scope
| Capability | User-visible outcome | Trusted implementation boundary |
|---|---|---|
| Policy Q&A | cited, permission-filtered answer or explicit uncertainty | hybrid retrieval + grounding validator |
| Leave | balance, request, cancel, status; manager decision | HR service transaction via HR MCP |
| IT support | ticket creation/status/authorized update/troubleshooting | IT service transaction via IT MCP |
| Notifications | internal inbox and workflow notifications | notification service via MCP |
| Admin/monitoring | configuration, health, authorized audit/AI observability | dedicated REST APIs and record filters |

## Out of scope for the POC
Real HRMS/Jira/Slack integrations, SSO, multi-tenant hosting, mobile apps, internet-time inference, paid observability, production HA, legal payroll processing, and unrestricted autonomous actions. The system uses only synthetic records and local mock services.

## Operating assumptions
- Local Windows 11 workstation, verified at approximately **7.81 GiB RAM**, Intel i5-1035G1 (4 cores/8 logical processors), Python 3.11.8, Node 24.16.0.
- Initial internet use is limited to dependency/model acquisition in a later approved phase. Runtime is designed to be offline on localhost.
- Documents are HR/IT policies and FAQs, not salary databases. Salary access is an authenticated transactional read, never general retrieval corpus content.

## Success definition
The POC is successful when the documented acceptance criteria in `19_evaluation_and_testing.md` are met on synthetic data, including unauthorized-action rejection, citation correctness, idempotent writes, and a usable local response path under resource limits.