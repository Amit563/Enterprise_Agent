# Agentic AI Architecture

## Exactly three core agents

| Agent | Handles | Allowed capabilities | Must not decide |
|---|---|---|---|
| Knowledge Agent | HR/IT policy, FAQs, unknown policy questions | hybrid authorized RAG, grounded Qwen answer | document ACL, fabricated citation, business state |
| HR Agent | profile, balance, leave, own salary, manager decision | HR MCP tools and deterministic formatting | identity, permissions, balance math, approval authority |
| IT Support Agent | troubleshooting, ticket create/status/update, notifications | IT/Notification MCP and IT RAG | ticket authorization/state transition/recipient authority |

## Routing and bounded execution

TF-IDF + Logistic Regression routes known intents. Greetings/help use static responses; deterministic requests use trusted services/tools; policy/troubleshooting uses RAG; low confidence asks clarification or optionally invokes a constrained local classifier. Authentication, authorization, validation, caching, security and intent routing are functional nodes, not LLM agents.

```mermaid
flowchart TD
 S[request context]-->N[normalize and guard]
 N-->R{deterministic classifier}
 R--knowledge-->K[Knowledge Agent]
 R--HR-->H[HR Agent]
 R--IT-->I[IT Support Agent]
 R--uncertain-->Q[clarify]
 H-->M[MCP validates signed principal]
 I-->M
 K-->F[grounding and citation check]
 M-->F
 Q-->F
 F-->Z[redact persist audit]
```

Checkpoint graph state by execution ID after nodes, excluding unnecessary raw sensitive values. Resume only safe reads or a mutation whose idempotency record proves it remains incomplete. Prompts are versioned; model tool suggestions are filtered through route-specific allowlists and revalidated by MCP/service.