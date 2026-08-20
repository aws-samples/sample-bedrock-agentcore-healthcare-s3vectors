import json
import sys
import os
from strands_agentcore.privacy_middleware import redact_data, PrivacyRole

def test_redaction():
    # Sample PHI data (based on FHIR structure)
    patient_data = {
        "patient_id": "P-999",
        "first_name": "Sarah",
        "last_name": "Johnson",
        "ssn": "123-45-6789",
        "date_of_birth": "2001-03-15",
        "diagnosis": "Type 2 Diabetes",
        "billing_info": {
            "member_id": "MEM-123",
            "insurance": "Family Planning Only"
        }
    }

    print("--- Original Data ---")
    print(json.dumps(patient_data, indent=2))

    # Test Billing Role (should redact name, ssn, dob, diagnosis)
    print("\n--- Redacted for Billing Agent ---")
    billing_view = redact_data(patient_data, PrivacyRole.BILLING)
    print(json.dumps(billing_view, indent=2))
    
    assert "REDACTED" in billing_view["first_name"]
    assert "REDACTED" in billing_view["ssn"]
    assert billing_view["patient_id"] == "P-999" # Allowed

    # Test Clinical Role (should redact name, ssn, dob, but allow diagnosis)
    print("\n--- Redacted for Clinical Agent ---")
    clinical_view = redact_data(patient_data, PrivacyRole.CLINICAL)
    print(json.dumps(clinical_view, indent=2))
    
    assert "REDACTED" in clinical_view["ssn"]
    assert clinical_view["diagnosis"] == "Type 2 Diabetes" # Allowed

    # Test Supervisor Role (should allow everything)
    print("\n--- View for Supervisor Agent ---")
    supervisor_view = redact_data(patient_data, PrivacyRole.SUPERVISOR)
    print(json.dumps(supervisor_view, indent=2))
    
    assert supervisor_view["ssn"] == "123-45-6789" # Allowed

    print("\n✅ Privacy Middleware tests passed!")

if __name__ == "__main__":
    test_redaction()
