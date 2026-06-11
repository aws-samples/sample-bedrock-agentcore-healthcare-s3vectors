# Cedar Policy - Healthcare Role Access Matrix

## Overview

AgentCore Policy uses [Cedar](https://www.cedarpolicy.com/) (AWS's open-source policy language) to enforce deterministic, role-based access control on healthcare agent tools. Policies are evaluated by AgentCore Gateway before every tool execution.

## Role Definitions

| Role | Description | Typical User |
|------|-------------|--------------|
| `radiologist` | Imaging specialist with full ACR guideline access | Dr. imaging specialists |
| `billing_specialist` | Financial staff managing CPT codes and prior auth | Hospital billing department |
| `clinician` | General clinical staff (physicians, nurses, PAs) | Primary care, emergency |
| `admin` | System administrator with unrestricted access | IT/system administrators |

## Access Matrix

| Tool | radiologist | billing_specialist | clinician | admin |
|------|:-----------:|:------------------:|:---------:|:-----:|
| `search_medical_guidelines` | ✅ | ❌ | ✅ | ✅ |
| `validate_radiology_report` | ✅ | ❌ | ❌ | ✅ |
| `find_similar_patients` | ❌ | ❌ | ✅ | ✅ |
| `query_medical_billing` | ❌ | ✅ | ✅ | ✅ |
| `calculate_supply_costs` | ❌ | ✅ | ❌ | ✅ |
| `check_authorization_requirements` | ❌ | ✅ | ❌ | ✅ |

## Rationale

1. **Radiology validation** is restricted to radiologists because clinical imaging decisions require specialized training. Misinterpretation of ACR guidelines by unqualified staff could lead to inappropriate imaging orders.

2. **Patient similarity** is restricted to clinicians because it accesses patient demographic and clinical data (FHIR records), subject to HIPAA minimum necessary rule.

3. **Cost calculation and prior auth** are restricted to billing specialists because unauthorized financial estimates shared with patients could create legal liability.

4. **Guidelines search** is broadly accessible because evidence-based guideline lookup supports clinical decision-making across all roles.

## How It Works

```
User (JWT with role claim) → AgentCore Runtime → Gateway intercepts tool call
                                                        ↓
                                          Cedar Policy Engine evaluates:
                                          - principal.getTag("role") from JWT
                                          - action (tool being called)
                                          - resource (Gateway ARN)
                                                        ↓
                                          PERMIT → tool executes
                                          DENY → 403 returned to agent
```

## Testing Policies

```bash
# Test as radiologist (should access guidelines + validation)
python tests/test_cedar_policies.py --role radiologist

# Test as billing_specialist (should access billing tools only)
python tests/test_cedar_policies.py --role billing_specialist

# Test as clinician (guidelines + patient similarity + billing query)
python tests/test_cedar_policies.py --role clinician
```

## Cedar Policy File

See [`gateway/policies/healthcare.cedar`](../gateway/policies/healthcare.cedar) for the full policy definitions.
