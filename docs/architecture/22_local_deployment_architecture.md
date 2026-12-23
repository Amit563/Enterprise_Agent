# Local Deployment Architecture

## Process and storage model

```mermaid
flowchart TB
 B[Browser localhost] --> F[Vite dev server or static frontend]
 B --> A[FastAPI : loopback]
 A --> O[Ollama localhost]
 A --> M[One MCP stdio child: HR IT notification groups]
 A --> DB[(storage/company_ai.sqlite)]
 A --> CV[(storage/chroma)]
 A --> FS[storage/uploads logs backups]
```

All processes bind to loopback (`127.0.0.1`) by default. The frontend is a development Vite process in development; a local static build can be served by FastAPI or a simple local server in final POC. Ollama is the sole LLM runtime. One MCP stdio child avoids an open network listener and unnecessary process overhead.

## Operational sequence (future phases)

1. Validate environment/secrets/path ACLs and migration version.
2. Start Ollama separately and verify expected model manifest.
3. Start FastAPI, which verifies SQLite/Chroma manifest and starts one bounded MCP child.
4. Start frontend dev/static server; browser uses configured localhost API origin.
5. Run health/readiness checks without exposing secrets or internal stack traces.

## Local protections

Windows user account/ACL protects storage and secrets. Use separate directories for uploads/quarantine, database, Chroma, logs and backups. Do not expose ports to LAN; do not disable firewall. Backups are local protected files. This POC intentionally provides no HA, remote multi-user access, TLS termination, Docker, Kubernetes, or cloud dependency.