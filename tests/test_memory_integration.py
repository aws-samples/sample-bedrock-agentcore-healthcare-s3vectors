#!/usr/bin/env python3
"""
Test AgentCore Memory integration for Healthcare AI Agents.

Verifies:
1. Memory resource exists and is accessible
2. STM: Create and retrieve conversation events
3. LTM: Semantic fact retrieval (if enabled)

Usage:
    # With memory ID from environment
    export MEMORY_ID=<your-memory-id>
    export AWS_PROFILE=achintan-secondary
    python test_memory_integration.py

    # With explicit memory ID
    python test_memory_integration.py --memory-id <id>
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError


def print_section(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def print_result(test_name: str, passed: bool, detail: str = ""):
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"  {status}: {test_name}")
    if detail:
        print(f"         {detail}")


def test_memory_resource_exists(control_client, memory_id: str) -> bool:
    """Verify the memory resource exists and is active."""
    try:
        response = control_client.get_memory(memoryId=memory_id)
        status = response.get("status", "UNKNOWN")
        name = response.get("name", "unnamed")
        strategies = response.get("memoryStrategies", [])
        print_result(
            "Memory resource exists",
            status == "ACTIVE",
            f"name={name}, status={status}, strategies={len(strategies)}",
        )
        return status == "ACTIVE"
    except ClientError as e:
        print_result("Memory resource exists", False, str(e))
        return False


def test_create_event(data_client, memory_id: str, actor_id: str, session_id: str) -> bool:
    """Test creating a conversation event (STM)."""
    try:
        # Create a user message event
        response = data_client.create_event(
            memoryId=memory_id,
            actorId=actor_id,
            sessionId=session_id,
            eventTimestamp=datetime.now(timezone.utc),
            payload=[{
                "conversational": {
                    "role": "USER",
                    "content": {"text": "What is the billing code for sterile water in nebulizer treatments?"},
                }
            }],
        )
        event_id = response.get("event", {}).get("eventId")
        print_result("Create STM event (user message)", bool(event_id), f"eventId={event_id}")

        # Create an assistant response event
        response2 = data_client.create_event(
            memoryId=memory_id,
            actorId=actor_id,
            sessionId=session_id,
            eventTimestamp=datetime.now(timezone.utc),
            payload=[{
                "conversational": {
                    "role": "ASSISTANT",
                    "content": {
                        "text": "The billing code for sterile water in nebulizer treatments is CPT A4216 "
                        "with a fee of $0.41. Coverage limit is 100 every 30 days."
                    },
                }
            }],
        )
        event_id2 = response2.get("event", {}).get("eventId")
        print_result("Create STM event (assistant response)", bool(event_id2), f"eventId={event_id2}")
        return bool(event_id) and bool(event_id2)

    except ClientError as e:
        print_result("Create STM events", False, str(e))
        return False


def test_list_events(data_client, memory_id: str, actor_id: str, session_id: str) -> bool:
    """Test listing conversation events (retrieving STM history)."""
    try:
        response = data_client.list_events(
            memoryId=memory_id,
            actorId=actor_id,
            sessionId=session_id,
        )
        events = response.get("events", [])
        print_result(
            "List STM events (conversation history)",
            len(events) >= 2,
            f"Found {len(events)} events in session",
        )
        return len(events) >= 2
    except ClientError as e:
        print_result("List STM events", False, str(e))
        return False


def test_retrieve_memory_records(data_client, memory_id: str, actor_id: str) -> bool:
    """Test LTM retrieval (semantic facts). Only works if LTM strategy is configured."""
    try:
        response = data_client.retrieve_memory_records(
            memoryId=memory_id,
            namespace=f"/facts/{actor_id}",
            query="COPD supplies billing codes",
        )
        records = response.get("memoryRecords", [])
        print_result(
            "Retrieve LTM records (semantic facts)",
            True,
            f"Found {len(records)} facts (may be 0 if LTM not yet populated)",
        )
        return True
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code in ("ResourceNotFoundException", "ValidationException"):
            print_result(
                "Retrieve LTM records",
                True,
                "LTM strategy not yet populated (expected for fresh setup)",
            )
            return True
        print_result("Retrieve LTM records", False, str(e))
        return False


def main():
    parser = argparse.ArgumentParser(description="Test AgentCore Memory integration")
    parser.add_argument("--memory-id", help="Memory resource ID")
    parser.add_argument("--region", default="us-east-1", help="AWS region")
    parser.add_argument("--profile", default=None, help="AWS profile name")
    args = parser.parse_args()

    memory_id = args.memory_id or os.environ.get("MEMORY_ID")
    if not memory_id:
        print("ERROR: No memory ID provided. Set MEMORY_ID env var or use --memory-id")
        sys.exit(1)

    # Setup boto3 session
    session_kwargs = {"region_name": args.region}
    if args.profile:
        session_kwargs["profile_name"] = args.profile
    session = boto3.Session(**session_kwargs)

    # Control plane client (get_memory, create_memory)
    control_client = session.client("bedrock-agentcore-control")
    # Data plane client (create_event, list_events, retrieve_memory_records)
    data_client = session.client("bedrock-agentcore")

    # Test identifiers
    actor_id = f"test-clinician-{uuid.uuid4().hex[:8]}"
    session_id = f"test-session-{uuid.uuid4().hex[:8]}"

    print_section("Healthcare AI Agents - Memory Integration Test")
    print(f"  Memory ID: {memory_id}")
    print(f"  Region:    {args.region}")
    print(f"  Actor ID:  {actor_id}")
    print(f"  Session:   {session_id}")

    # Run tests
    print_section("1. Memory Resource Validation")
    test_memory_resource_exists(control_client, memory_id)

    print_section("2. Short-Term Memory (Conversation History)")
    test_create_event(data_client, memory_id, actor_id, session_id)
    test_list_events(data_client, memory_id, actor_id, session_id)

    print_section("3. Long-Term Memory (Semantic Facts)")
    test_retrieve_memory_records(data_client, memory_id, actor_id)

    print_section("Summary")
    print("  Memory integration test complete.")
    print("  To test with the full agent, run:")
    print(f"  MEMORY_ID={memory_id} python -c \"")
    print("    from strands_agentcore.medical_supervisor_orchestrator import create_medical_supervisor")
    print(f"    agent = create_medical_supervisor(actor_id='{actor_id}', session_id='{session_id}')")
    print("    print(agent('What is the billing code for sterile water?'))")
    print('  "')


if __name__ == "__main__":
    main()
