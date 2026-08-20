import boto3
import json
from typing import Dict, Any
from strands import Agent, tool
from strands.models import BedrockModel
from .privacy_middleware import PrivacyRole, privacy_guarded_tool

# Import agent tools and instructions
from .medical_billing_agent import medical_billing_agent_instruction, medical_billing_agent_tools, query_medical_billing, calculate_supply_costs, check_authorization_requirements
from .patient_similarity_agent import patient_similarity_agent_instruction, patient_similarity_agent_tools, find_similar_patients
from .acr_guidelines_agent import acr_guidelines_agent_instruction, acr_guidelines_agent_tools, search_medical_guidelines, validate_radiology_report

# Lazy initialization globals
_bedrock_model = None
_account_id = None
_region = None

def _get_aws_config():
    """Lazy load AWS configuration to avoid initialization timeout."""
    global _account_id, _region
    if _account_id is None or _region is None:
        sts_client = boto3.client('sts')
        _account_id = sts_client.get_caller_identity()['Account']
        _region = boto3.Session().region_name
        print(f"Region: {_region}")
        print(f"Account ID: {_account_id}")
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
            streaming=False
        )
    return _bedrock_model

# Define agent tools following "Agents as Tools" pattern
@tool
@privacy_guarded_tool(PrivacyRole.SUPERVISOR)
def medical_billing_agent(query: str) -> str:
    """
    Get medical billing codes, fees, and coverage information using Strands framework
    
    Args:
        query: Medical supply needs or billing questions
    
    Returns:
        CPT codes, fees, coverage limits, and authorization requirements
    """
    try:
        billing_agent = Agent(
            model=_get_bedrock_model(),
            tools=[query_medical_billing, calculate_supply_costs, check_authorization_requirements],
            system_prompt=medical_billing_agent_instruction
        )
        response = billing_agent(query)
        print("Medical Billing Agent Response:")
        print(response)
        return response
    except Exception as e:
        print(f"Error in medical billing agent: {e}")
        raise

@tool
@privacy_guarded_tool(PrivacyRole.SUPERVISOR)
def patient_similarity_agent(query: str) -> str:
    """
    Find similar patients using FHIR data with Strands framework
    
    Args:
        query: Patient characteristics or clinical description
    
    Returns:
        Similar patient records and analysis
    """
    try:
        similarity_agent = Agent(
            model=_get_bedrock_model(),
            tools=[find_similar_patients],
            system_prompt=patient_similarity_agent_instruction
        )
        response = similarity_agent(query)
        print("Patient Similarity Agent Response:")
        print(response)
        return response
    except Exception as e:
        print(f"Error in patient similarity agent: {e}")
        raise

@tool
@privacy_guarded_tool(PrivacyRole.SUPERVISOR)
def acr_guidelines_agent(query: str) -> str:
    """
    Search ACR guidelines and validate radiology reports using Strands framework
    
    Args:
        query: Clinical scenario, imaging question, or radiology report to validate
    
    Returns:
        ACR guideline recommendations and radiology report validation
    """
    try:
        guidelines_agent = Agent(
            model=_get_bedrock_model(),
            tools=[search_medical_guidelines, validate_radiology_report],
            system_prompt=acr_guidelines_agent_instruction
        )
        response = guidelines_agent(query)
        print("ACR Guidelines Agent Response:")
        print(response)
        return response
    except Exception as e:
        print(f"Error in ACR guidelines agent: {e}")
        raise

# Define medical supervisor agent configuration
agent_name = "medical-knowledge-base-supervisor"
agent_description = "Multi-agent medical knowledge base system for healthcare decision support with respiratory billing"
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

RESPONSE FORMAT:
1. Delegate to appropriate agent(s) based on query type
2. Synthesize results from multiple agents when relevant
3. Provide practical, actionable information
4. Include specific CPT codes, costs, and coverage limits when applicable
5. Flag prior authorization requirements

SAMPLE WORKFLOWS:
- "I was diagnosed with COPD, what will I need?" → Use acr_guidelines_agent + medical_billing_agent
- "What supplies are covered for oxygen therapy?" → Use medical_billing_agent
- "Find patients similar to mine" → Use patient_similarity_agent
- "What are ACR guidelines for chest imaging?" → Use acr_guidelines_agent
- "Validate this radiology report" → Use acr_guidelines_agent

Always emphasize that results require professional medical judgment and proper clinical documentation.
"""

# Create the medical supervisor orchestrator agent
try:
    medical_supervisor = Agent(
        model=_get_bedrock_model(),
        system_prompt=agent_instruction,
        callback_handler=None,
        # Associate specialized medical agents as tools
        tools=[medical_billing_agent, patient_similarity_agent, acr_guidelines_agent]
    )
    print(f"Successfully created medical supervisor agent: {agent_name}")
except Exception as e:
    print(f"Error creating medical supervisor agent: {e}")
    raise

# Export the supervisor agent for use
__all__ = ['medical_supervisor', 'agent_name', 'agent_description']
