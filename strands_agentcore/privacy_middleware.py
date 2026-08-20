import json
import logging
import hashlib
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

# Configure privacy logger
logger = logging.getLogger("AgentPrivacyMiddleware")
logger.setLevel(logging.INFO)

class PrivacyRole:
    SUPERVISOR = "medical_supervisor"
    BILLING = "medical_billing_agent"
    SIMILARITY = "patient_similarity_agent"
    CLINICAL = "acr_guidelines_agent"
    AUDITOR = "privacy_auditor"

# Define sensitive PHI fields and their allowed roles
PHI_POLICY = {
    "patient_name": [PrivacyRole.SUPERVISOR, PrivacyRole.SIMILARITY],
    "first_name": [PrivacyRole.SUPERVISOR, PrivacyRole.SIMILARITY],
    "last_name": [PrivacyRole.SUPERVISOR, PrivacyRole.SIMILARITY],
    "ssn": [PrivacyRole.SUPERVISOR],
    "date_of_birth": [PrivacyRole.SUPERVISOR, PrivacyRole.SIMILARITY],
    "phone": [PrivacyRole.SUPERVISOR],
    "address": [PrivacyRole.SUPERVISOR],
    "patient_id": [PrivacyRole.SUPERVISOR, PrivacyRole.BILLING, PrivacyRole.SIMILARITY],
    "member_id": [PrivacyRole.SUPERVISOR, PrivacyRole.BILLING],
    "diagnosis": [PrivacyRole.SUPERVISOR, PrivacyRole.CLINICAL, PrivacyRole.SIMILARITY],
    "clinical_information": [PrivacyRole.SUPERVISOR, PrivacyRole.CLINICAL],
    "medical_history": [PrivacyRole.SUPERVISOR, PrivacyRole.CLINICAL],
}

def _get_hash(value: str) -> str:
    """Create a stable hash for redacted values to maintain referential integrity."""
    return hashlib.sha256(str(value).encode()).hexdigest()[:8]

def redact_data(data: Any, role: str, audit_context: Optional[Dict[str, Any]] = None) -> Any:
    """
    Recursively redact PHI from a data structure based on the agent's role.
    
    Args:
        data: The JSON-like data structure to redact.
        role: The PrivacyRole of the agent receiving the data.
        audit_context: Metadata for the audit log (e.g., session_id, source_agent).
    """
    if audit_context is None:
        audit_context = {}

    def process(obj: Any, path: str = "") -> Any:
        if isinstance(obj, dict):
            new_dict = {}
            for key, value in obj.items():
                current_path = f"{path}.{key}" if path else key
                
                # Check if this key is a known PHI field
                if key in PHI_POLICY:
                    allowed_roles = PHI_POLICY[key]
                    if role not in allowed_roles:
                        # Redact the value
                        redacted_val = f"[REDACTED:{_get_hash(str(value))}]"
                        new_dict[key] = redacted_val
                        _log_redaction(key, role, audit_context)
                        continue
                
                new_dict[key] = process(value, current_path)
            return new_dict
        elif isinstance(obj, list):
            return [process(item, path) for item in obj]
        return obj

    return process(data)

def _log_redaction(field: str, role: str, context: Dict[str, Any]):
    """Log a redaction event for the audit trail."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "PHI_REDACTION",
        "field": field,
        "recipient_role": role,
        "session_id": context.get("session_id", "unknown"),
        "source_agent": context.get("source_agent", "system"),
        "compliance": "HIPAA-164.314(b)"
    }
    logger.info(f"AUDIT_TRAIL: {json.dumps(entry)}")
    # In a real AWS environment, this would go to CloudWatch Logs or Kinesis Firehose

def privacy_guarded_tool(role: str):
    """Decorator to automatically redact PHI from tool outputs."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            try:
                # Try to parse as JSON if it's a string
                if isinstance(result, str):
                    data = json.loads(result)
                    redacted = redact_data(data, role)
                    return json.dumps(redacted)
                return redact_data(result, role)
            except:
                return result
        return wrapper
    return decorator
