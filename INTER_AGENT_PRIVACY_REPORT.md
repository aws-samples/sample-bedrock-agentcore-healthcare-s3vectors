# Inter-Agent Privacy & Audit Middleware for Healthcare AI

## Overview
This contribution introduces a specialized **Privacy & Audit Middleware** designed for multi-agent healthcare systems running on Amazon Bedrock AgentCore. It implements a "Least Privilege" data layer that automatically detects and redacts Protected Health Information (PHI) when agents communicate with each other.

## Key Features

### 1. Role-Based Redaction (Least Privilege)
The middleware enforces data access policies based on the specific role of each agent. For example:
- **Medical Billing Agent**: Can see `patient_id` and `billing_info` but clinical diagnoses and full patient names are redacted.
- **ACR Guidelines Agent**: Can see clinical `diagnosis` for validation but personal identifiers like `ssn` and `phone` are redacted.
- **Medical Supervisor**: Maintains full clinical oversight with access to all relevant data.

### 2. Automated PHI Detection
Utilizes a schema-aware inspection engine to identify sensitive fields (SSN, DOB, Names, etc.) within JSON-RPC payloads exchanged between agents.

### 3. Referential Integrity via Hashing
Redacted values are replaced with stable hashes (e.g., `[REDACTED:7e8c729e]`). This allows agents to perform joins or referential checks across different messages without ever seeing the raw sensitive data.

### 4. Immutable Audit Trail
Generates detailed audit logs for every redaction event, documenting:
- Recipient Agent Role
- Field Redacted
- Session ID
- Compliance Tag (HIPAA-164.314(b))

## Implementation Details

### Middleware Core
- **`strands_agentcore/privacy_middleware.py`**: The central logic for redaction and auditing.
- **`@privacy_guarded_tool`**: A decorator that can be applied to any agent tool to automatically secure its output.

### Integration
- **`medical_supervisor_orchestrator.py`**: Integrated at the delegation layer.
- **Specialist Agents**: `medical_billing_agent.py`, `patient_similarity_agent.py`, and `acr_guidelines_agent.py` now use the privacy layer to protect data at the source.

## Verification
A test suite (`test_privacy_middleware.py`) has been included to verify the redaction logic across different roles.
```bash
export PYTHONPATH=$PYTHONPATH:.
python3 test_privacy_middleware.py
```

## Compliance Note
This implementation follows the **HIPAA Security Rule** technical safeguards for access control and audit controls, specifically targeting the protection of ePHI during inter-service communication in distributed AI architectures.
