#!/usr/bin/env python3
"""
End-to-end integration test for Healthcare AI Agents.

Tests the full flow: Authenticate → Query Agent → Verify Memory → Check Routing

Requires:
    export AWS_PROFILE=achintan-secondary
    export AWS_DEFAULT_REGION=us-east-1
    export MEMORY_ID=healthcare_ai_agents_memory-JyyFM65oo7
    export COGNITO_USER_POOL_ID=us-east-1_s1n6pYSdH
    export COGNITO_CLIENT_ID=1pl7igrhldgti0kvaq9p6f26vj

Usage:
    python tests/test_e2e_integration.py
    python tests/test_e2e_integration.py --role radiologist
    python tests/test_e2e_integration.py --skip-agent  # Skip LLM calls (fast)
"""

import argparse
import json
import os
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import boto3
from botocore.exceptions import ClientError

# Test user credentials
TEST_USERS = {
    "radiologist": {
        "username": "dr.radiology@hospital.example",
        "password": "RadioPass123!",
        "expected_tools": ["search_medical_guidelines", "validate_radiology_report"],
        "test_query": "What are ACR guidelines for routine chest X-ray?",
    },
    "billing_specialist": {
        "username": "billing.specialist@hospital.example",
        "password": "BillingPass123!",
        "expected_tools": ["query_medical_billing", "calculate_supply_costs", "check_authorization_requirements"],
        "test_query": "What is the billing code for sterile water in nebulizer treatments?",
    },
    "clinician": {
        "username": "dr.clinician@hospital.example",
        "password": "ClinicianPass123!",
        "expected_tools": ["search_medical_guidelines", "find_similar_patients", "query_medical_billing"],
        "test_query": "What is the billing code for oxygen therapy equipment?",
    },
    "admin": {
        "username": "admin@hospital.example",
        "password": "AdminPass123!",
        "expected_tools": ["search_medical_guidelines", "validate_radiology_report",
                          "find_similar_patients", "query_medical_billing",
                          "calculate_supply_costs", "check_authorization_requirements"],
        "test_query": "I was diagnosed with COPD. What supplies will I need?",
    },
}


class IntegrationTestRunner:
    """Run end-to-end integration tests."""

    def __init__(self):
        self.results = []
        self.region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")

    def run_test(self, name: str, test_fn) -> bool:
        """Run a single test and record result."""
        try:
            start = time.time()
            result = test_fn()
            elapsed = time.time() - start
            passed = result is True
            self.results.append({
                "name": name,
                "passed": passed,
                "elapsed": round(elapsed, 2),
                "detail": "" if passed else str(result),
            })
            status = "✅" if passed else "❌"
            print(f"  {status} {name} ({elapsed:.1f}s)")
            return passed
        except Exception as e:
            self.results.append({"name": name, "passed": False, "detail": str(e)})
            print(f"  ❌ {name}: {e}")
            return False

    def test_cognito_auth(self, role: str) -> bool:
        """Test Cognito authentication for a role."""
        from streamlit_app.agent_client import CognitoAuthenticator

        user = TEST_USERS[role]
        auth = CognitoAuthenticator()
        auth.authenticate(user["username"], user["password"])

        if not auth.is_authenticated:
            return "Authentication failed"
        if auth.user_info.get("role") != role:
            return f"Expected role={role}, got {auth.user_info.get('role')}"
        if not auth.actor_id:
            return "No actor_id extracted from JWT"
        return True

    def test_memory_create_event(self) -> bool:
        """Test creating a memory event."""
        memory_id = os.environ.get("MEMORY_ID")
        if not memory_id:
            return "MEMORY_ID not set"

        client = boto3.client("bedrock-agentcore", region_name=self.region)
        from datetime import datetime, timezone

        session_id = f"e2e-test-{uuid.uuid4().hex[:8]}"
        response = client.create_event(
            memoryId=memory_id,
            actorId="e2e-test-runner",
            sessionId=session_id,
            eventTimestamp=datetime.now(timezone.utc),
            payload=[{
                "conversational": {
                    "role": "USER",
                    "content": {"text": "Integration test message"},
                }
            }],
        )
        event_id = response.get("event", {}).get("eventId")
        if not event_id:
            return "No event ID returned"
        return True

    def test_memory_list_events(self) -> bool:
        """Test listing memory events."""
        memory_id = os.environ.get("MEMORY_ID")
        client = boto3.client("bedrock-agentcore", region_name=self.region)

        response = client.list_events(
            memoryId=memory_id,
            actorId="test-clinician-001",  # From initial test
            sessionId="test-session-001",
        )
        events = response.get("events", [])
        if not events:
            return "No events found (expected at least 1 from setup)"
        return True

    def test_code_interpreter(self) -> bool:
        """Test Code Interpreter execution."""
        from tools.code_interpreter import HealthcareCodeInterpreter

        ci = HealthcareCodeInterpreter(self.region)
        result = ci.execute_python("print(2 + 2)")
        ci.cleanup()

        data = json.loads(result)
        if not data or data[0].get("isError"):
            return f"Code execution failed: {data}"
        if "4" not in data[0].get("stdout", ""):
            return f"Unexpected output: {data[0].get('stdout')}"
        return True

    def test_s3_vectors_billing(self) -> bool:
        """Test S3 Vector query for billing data."""
        bedrock_client = boto3.client("bedrock-runtime", region_name=self.region)
        s3_vectors = boto3.client("s3vectors", region_name=self.region)

        response = bedrock_client.invoke_model(
            modelId="amazon.titan-embed-text-v2:0",
            body=json.dumps({"inputText": "oxygen therapy", "dimensions": 1024, "normalize": True}),
        )
        embedding = json.loads(response["body"].read())["embedding"]

        result = s3_vectors.query_vectors(
            vectorBucketName="medical-respiratory-billing-bucket",
            indexName="respiratory-billing-index",
            queryVector={"float32": embedding},
            topK=3,
            returnMetadata=True,
            returnDistance=True,
        )
        vectors = result.get("vectors", [])
        if not vectors:
            return "No billing vectors returned"
        if not vectors[0].get("metadata", {}).get("cpt_code"):
            return "No CPT code in metadata"
        return True

    def test_s3_vectors_fhir(self) -> bool:
        """Test S3 Vector query for FHIR data."""
        bedrock_client = boto3.client("bedrock-runtime", region_name=self.region)
        s3_vectors = boto3.client("s3vectors", region_name=self.region)

        response = bedrock_client.invoke_model(
            modelId="amazon.titan-embed-text-v2:0",
            body=json.dumps({"inputText": "pediatric patient respiratory", "dimensions": 1024, "normalize": True}),
        )
        embedding = json.loads(response["body"].read())["embedding"]

        result = s3_vectors.query_vectors(
            vectorBucketName="medical-fhir-data-bucket",
            indexName="fhir-data-index",
            queryVector={"float32": embedding},
            topK=3,
            returnMetadata=True,
            returnDistance=True,
        )
        vectors = result.get("vectors", [])
        if not vectors:
            return "No FHIR vectors returned"
        return True

    def test_full_agent_query(self, role: str) -> bool:
        """Test full agent invocation with auth context."""
        from strands_agentcore.medical_supervisor_orchestrator import create_medical_supervisor

        user = TEST_USERS[role]
        supervisor = create_medical_supervisor(
            actor_id=f"e2e-{role}",
            session_id=f"e2e-{uuid.uuid4().hex[:8]}",
            use_memory=False,  # Skip memory for speed
        )
        response = supervisor(user["test_query"])
        response_text = str(response)

        if len(response_text) < 50:
            return f"Response too short ({len(response_text)} chars)"
        return True

    def print_summary(self):
        """Print test results summary."""
        total = len(self.results)
        passed = sum(1 for r in self.results if r["passed"])
        failed = total - passed

        print("\n" + "=" * 60)
        print(f"  Integration Test Results: {passed}/{total} passed")
        print("=" * 60)

        if failed:
            print("\n  Failed tests:")
            for r in self.results:
                if not r["passed"]:
                    print(f"    ❌ {r['name']}: {r['detail']}")

        print(f"\n  Total time: {sum(r.get('elapsed', 0) for r in self.results):.1f}s")
        return failed == 0


def main():
    parser = argparse.ArgumentParser(description="E2E integration tests")
    parser.add_argument("--role", choices=list(TEST_USERS.keys()), help="Test specific role only")
    parser.add_argument("--skip-agent", action="store_true", help="Skip LLM agent calls (faster)")
    args = parser.parse_args()

    print("=" * 60)
    print("  Healthcare AI Agents - E2E Integration Tests")
    print("=" * 60)

    runner = IntegrationTestRunner()
    roles = [args.role] if args.role else list(TEST_USERS.keys())

    # 1. Authentication tests
    print("\n📋 Authentication (Cognito)")
    for role in roles:
        runner.run_test(f"Auth: {role}", lambda r=role: runner.test_cognito_auth(r))

    # 2. Memory tests
    print("\n🧠 Memory (AgentCore)")
    runner.run_test("Memory: create event", runner.test_memory_create_event)
    runner.run_test("Memory: list events", runner.test_memory_list_events)

    # 3. Code Interpreter
    print("\n💻 Code Interpreter")
    runner.run_test("Code Interpreter: execute", runner.test_code_interpreter)

    # 4. Data source tests
    print("\n📊 Data Sources (S3 Vectors)")
    runner.run_test("S3 Vectors: billing query", runner.test_s3_vectors_billing)
    runner.run_test("S3 Vectors: FHIR query", runner.test_s3_vectors_fhir)

    # 5. Full agent tests (optional - slow)
    if not args.skip_agent:
        print("\n🤖 Full Agent Invocation (slow)")
        role = roles[0]  # Test one role to save time/cost
        runner.run_test(f"Agent query: {role}", lambda: runner.test_full_agent_query(role))
    else:
        print("\n🤖 Agent invocation: SKIPPED (--skip-agent)")

    # Summary
    all_passed = runner.print_summary()
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
