"""
Medical Supervisor Orchestrator with AgentCore Memory.

Implements the "Agents as Tools" pattern from Strands framework where
specialized healthcare agents are registered as tools on the supervisor.

Memory Integration:
- STM: Maintains multi-turn conversation context within a session
- LTM: Recalls patient interaction history across sessions (optional)

The supervisor is created per-session via create_medical_supervisor() to bind
each conversation to its own memory context.
"""

import boto3
import json
import logging
import os
from typing import Optional
from strands import Agent, tool
from strands.models import BedrockModel

from .medical_billing_agent import (
    medical_billing_agent_instruction,
    query_medical_billing,
    calculate_supply_costs,
    check_authorization_requirements,
)
from .patient_similarity_agent import (
    patient_similarity_agent_instruction,
    find_similar_patients,
)
from .acr_guidelines_agent import (
    acr_guidelines_agent_instruction,
    search_medical_guidelines,
    validate_radiology_report,
)
from .memory_manager import create_memory_session_manager

# Code Interpreter for billing calculations
from tools.code_interpreter.billing_tools import execute_billing_calculation

logger = logging.getLogger(__name__)

# Lazy initialization globals
_bedrock_model = None
_account_id = None
_region = None


def _get_aws_config():
    """Lazy load AWS configuration to avoid initialization timeout."""
    global _account_id, _region
    if _account_id is None or _region is None:
        sts_client = boto3.client("sts")
        _account_id = sts_client.get_caller_identity()["Account"]
        _region = boto3.Session().region_name or os.environ.get(
            "AWS_DEFAULT_REGION", "us-east-1"
        )
        logger.info(f"Region: {_region}, Account: {_account_id}")
    return _account_id, _region


def _get_bedrock_model():
    """Lazy load Bedrock model to avoid initialization timeout."""
    global _bedrock_model
    if _bedrock_model is None:
        _, region = _get_aws_config()
        _bedrock_model = BedrockModel(
            model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
            region_name=region,
            temperature=0.1,
            streaming=False,
        )
    return _bedrock_model


# --- Specialized Agent Tools (Agents as Tools pattern) ---


@tool
def medical_billing_agent(query: str) -> str:
    """Get medical billing codes, fees, and coverage information.

    Args:
        query: Medical supply needs or billing questions

    Returns:
        CPT codes, fees, coverage limits, and authorization requirements
    """
    try:
        billing_agent = Agent(
            model=_get_bedrock_model(),
            tools=[
                query_medical_billing,
                calculate_supply_costs,
                check_authorization_requirements,
                execute_billing_calculation,
            ],
            system_prompt=medical_billing_agent_instruction,
        )
        response = billing_agent(query)
        logger.info("Medical Billing Agent completed")
        return response
    except Exception as e:
        logger.error(f"Error in medical billing agent: {e}")
        raise


@tool
def patient_similarity_agent(query: str) -> str:
    """Find similar patients using FHIR data and vector similarity.

    Args:
        query: Patient characteristics or clinical description

    Returns:
        Similar patient records with demographic and clinical similarity scores
    """
    try:
        similarity_agent = Agent(
            model=_get_bedrock_model(),
            tools=[find_similar_patients],
            system_prompt=patient_similarity_agent_instruction,
        )
        response = similarity_agent(query)
        logger.info("Patient Similarity Agent completed")
        return response
    except Exception as e:
        logger.error(f"Error in patient similarity agent: {e}")
        raise


@tool
def acr_guidelines_agent(query: str) -> str:
    """Search ACR guidelines and validate radiology reports.

    Args:
        query: Clinical scenario, imaging question, or radiology report to validate

    Returns:
        ACR guideline recommendations and radiology report validation
    """
    try:
        guidelines_agent = Agent(
            model=_get_bedrock_model(),
            tools=[search_medical_guidelines, validate_radiology_report],
            system_prompt=acr_guidelines_agent_instruction,
        )
        response = guidelines_agent(query)
        logger.info("ACR Guidelines Agent completed")
        return response
    except Exception as e:
        logger.error(f"Error in ACR guidelines agent: {e}")
        raise


# --- Supervisor Configuration ---

agent_name = "medical-knowledge-base-supervisor"
agent_description = (
    "Multi-agent medical knowledge base system for healthcare decision support "
    "with AgentCore Memory for cross-session context awareness"
)

agent_instruction = """You are a medical AI supervisor that coordinates specialized healthcare agents for comprehensive patient care.

You have access to three specialized agents:
1. medical_billing_agent - Provides CPT codes, fees, and coverage for medical supplies
2. patient_similarity_agent - Finds similar patients using FHIR data
3. acr_guidelines_agent - Searches ACR guidelines and validates radiology reports

DELEGATION RULES:
- For billing questions, supply costs, CPT codes: Use medical_billing_agent
- For finding similar patients or case studies: Use patient_similarity_agent
- For ACR guidelines, imaging protocols, radiology report validation: Use acr_guidelines_agent
- For comprehensive care (like COPD patient onboarding): Use multiple agents

MEMORY AWARENESS:
- You have access to conversation history from this session (short-term memory)
- If long-term memory is enabled, you may recall facts from prior sessions
- Use context from previous turns to provide continuity (e.g., "earlier you asked about COPD supplies")
- Do not ask for information the user already provided in this session

RESPONSE FORMAT:
1. Delegate to appropriate agent(s) based on query type
2. Synthesize results from multiple agents when relevant
3. Provide practical, actionable information
4. Include specific CPT codes, costs, and coverage limits when applicable
5. Flag prior authorization requirements

Always emphasize that results require professional medical judgment and proper clinical documentation.
"""


def create_medical_supervisor(
    actor_id: str = "anonymous",
    session_id: str = "default",
    use_memory: bool = True,
) -> Agent:
    """Create a medical supervisor agent with memory bound to a session.

    This is the primary entry point for creating the healthcare orchestrator.
    Each invocation creates a fresh agent with its own memory session, ensuring
    conversation isolation between users/sessions.

    Args:
        actor_id: User/clinician identifier (from auth token or default).
        session_id: Conversation session identifier.
        use_memory: Whether to attach AgentCore Memory. Set False for local
            testing without memory infrastructure.

    Returns:
        Configured Strands Agent with memory and specialized healthcare tools.
    """
    session_manager = None

    if use_memory and os.environ.get("MEMORY_ID"):
        try:
            session_manager = create_memory_session_manager(
                actor_id=actor_id,
                session_id=session_id,
            )
            logger.info(f"Memory attached: actor={actor_id}, session={session_id}")
        except Exception as e:
            logger.warning(f"Memory initialization failed, proceeding without: {e}")
            session_manager = None

    agent_kwargs = {
        "model": _get_bedrock_model(),
        "system_prompt": agent_instruction,
        "tools": [medical_billing_agent, patient_similarity_agent, acr_guidelines_agent],
    }

    if session_manager:
        agent_kwargs["session_manager"] = session_manager

    supervisor = Agent(**agent_kwargs)
    logger.info(f"Medical supervisor created: memory={'yes' if session_manager else 'no'}")
    return supervisor


# --- Backward-compatible module-level agent ---
# For existing code that imports `medical_supervisor` directly (e.g., lambda_handler.py).
# This creates a supervisor without memory (no actor/session context at import time).
# Production code should use create_medical_supervisor() with proper session info.

_default_supervisor = None


def _get_default_supervisor():
    """Get or create a default supervisor for backward compatibility."""
    global _default_supervisor
    if _default_supervisor is None:
        _default_supervisor = create_medical_supervisor(
            actor_id="system",
            session_id="default",
            use_memory=False,
        )
    return _default_supervisor


class _LazySupervisor:
    """Proxy that lazily creates the supervisor on first call."""

    def __call__(self, prompt: str):
        return _get_default_supervisor()(prompt)

    def __getattr__(self, name):
        return getattr(_get_default_supervisor(), name)


medical_supervisor = _LazySupervisor()

__all__ = [
    "medical_supervisor",
    "create_medical_supervisor",
    "agent_name",
    "agent_description",
]
