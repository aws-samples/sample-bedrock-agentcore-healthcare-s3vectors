"""
AgentCore Gateway tools for Healthcare AI Agents.

This directory contains Lambda function implementations for AgentCore Gateway
tool targets. Each subdirectory represents one Gateway Target with:
- tool_spec.json: MCP-compatible tool schema definitions
- *_lambda.py: Lambda handler implementation

Gateway Architecture:
  Agent → AgentCore Runtime → Gateway (Cedar Policy) → Lambda Target → Response

Tool Targets:
- acr_guidelines: search_medical_guidelines, validate_radiology_report
- medical_billing: query_medical_billing, calculate_supply_costs, check_authorization_requirements
- patient_similarity: find_similar_patients

Cedar Policy enforcement happens at the Gateway level before Lambda invocation.
See gateway/policies/healthcare.cedar for access control definitions.
"""
