# AgentCore Platform Components

This document describes all Amazon Bedrock AgentCore components integrated into the Healthcare AI Agents solution.

## Component Matrix

| # | AgentCore Service | Integration | Purpose |
|---|---|---|---|
| 1 | **Runtime** | `deploy.sh` / `.bedrock_agentcore.yaml` | Serverless hosting with session isolation |
| 2 | **Memory** | `strands_agentcore/memory_manager.py` | STM (multi-turn) + LTM (cross-session facts) |
| 3 | **Gateway** | `gateway/tools/` | MCP endpoints with Cedar policy enforcement |
| 4 | **Identity** | `cognito-auth.yaml` + `agent_client.py` | Cognito User Pool, JWT auth, role claims |
| 5 | **Policy** | `gateway/policies/healthcare.cedar` | Role-based tool access (4 roles, 6 tools) |
| 6 | **Code Interpreter** | `tools/code_interpreter/` | Sandboxed billing cost calculations |
| 7 | **Observability** | `strands_agentcore/observability.py` | OTEL spans for agent/tool/memory tracing |
| 8 | **Evaluations** | `evaluations/` | 12-case clinical accuracy test suite |

## Architecture Flow

```
User (Clinician)
  │
  ├─ Cognito Login ──► JWT with role + groups claims
  │
  ▼
Streamlit App (or API)
  │
  ├─ Pass JWT + session_id + actor_id
  │
  ▼
AgentCore Runtime
  │
  ├─ Memory: Load STM (conversation history) + LTM (patient facts)
  │
  ├─ Supervisor Agent routes to specialized agents
  │   ├── ACR Guidelines Agent ──► Knowledge Base (OpenSearch)
  │   ├── Medical Billing Agent ──► S3 Vectors + Code Interpreter
  │   └── Patient Similarity Agent ──► S3 Vectors (FHIR)
  │
  ├─ Gateway: Cedar Policy checks role before tool execution
  │
  ├─ Observability: OTEL spans emitted for each step
  │
  └─ Memory: Store conversation turn (STM) + extract facts (LTM)
```

## Deployment Resources (Account 063337766236)

| Resource | Type | Identifier |
|----------|------|------------|
| AgentCore Memory | Memory | `healthcare_ai_agents_memory-JyyFM65oo7` |
| Cognito User Pool | Auth | `us-east-1_s1n6pYSdH` |
| Cognito Client | App | `1pl7igrhldgti0kvaq9p6f26vj` |
| S3 Vectors (FHIR) | Data | `medical-fhir-data-bucket` / `fhir-data-index` |
| S3 Vectors (Billing) | Data | `medical-respiratory-billing-bucket` / `respiratory-billing-index` |
| CloudFormation | Infra | `healthcare-ai-cognito-auth` |

## Cost Estimate (Idle / Low Usage)

| Component | Idle Cost | Per-Use Cost |
|-----------|-----------|--------------|
| Memory (STM) | Free (included with Runtime) | — |
| Memory (LTM) | — | $0.75/1K records stored, $0.50/1K retrievals |
| Code Interpreter | $0 idle | ~$0.0001/session-second |
| Cognito | Free tier (50K MAU) | — |
| S3 Vectors | ~$0.02/month | $0.004/1K queries |
| Runtime | $0 idle (scales to zero) | Per-invocation |
| Observability | — | CloudWatch standard pricing |

**Total idle cost: < $1/month** for this demo configuration.
