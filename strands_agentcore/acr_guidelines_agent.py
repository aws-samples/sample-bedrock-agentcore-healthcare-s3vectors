#!/usr/bin/env python3
"""
ACR Guidelines Agent using Medical Knowledge Base
Provides ACR guideline search and radiology report validation.
"""

import boto3
import json
import os
from strands import tool
from .privacy_middleware import PrivacyRole, privacy_guarded_tool

# Get AWS account details
region = os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')
sts_client = boto3.client('sts')
account_id = sts_client.get_caller_identity()['Account']

# Initialize AWS clients
bedrock_client = boto3.client('bedrock-runtime', region_name=region)
bedrock_agent_runtime = boto3.client('bedrock-agent-runtime', region_name=region)
s3_vectors_client = boto3.client('s3vectors', region_name=region)

# Knowledge Base configuration - use environment variable or discover available KB
KB_ID = os.environ.get('KNOWLEDGE_BASE_ID')
if not KB_ID:
    try:
        # Try to find an available Knowledge Base
        bedrock_agent_client = boto3.client('bedrock-agent', region_name=region)
        response = bedrock_agent_client.list_knowledge_bases()
        kbs = response.get('knowledgeBaseSummaries', [])
        active_kbs = [kb for kb in kbs if kb['status'] == 'ACTIVE']
        if active_kbs:
            KB_ID = active_kbs[0]['knowledgeBaseId']
            print(f"Using Knowledge Base: {KB_ID} - {active_kbs[0]['name']}")
        else:
            print("No active Knowledge Bases found")
            KB_ID = None
    except Exception as e:
        print(f"Error discovering Knowledge Base: {e}")
        KB_ID = None

KB_MODEL_ARN = 'arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0'

print(f"Region: {region}")
print(f"Account ID: {account_id}")

acr_guidelines_agent_name = 'ACR-guidelines-agent-strands'
acr_guidelines_agent_description = "ACR guidelines search and radiology report validation using Strands framework"
acr_guidelines_agent_instruction = """
You are an ACR guidelines agent that searches medical guidelines and validates radiology reports.

CORE FUNCTION:
1. Use search_medical_guidelines to find relevant ACR medical guidelines
2. Use validate_radiology_report to validate radiology reports against ACR standards

RESPONSE FORMAT:
- If similarity scores > 0.3: Provide specific details from the found guidelines
- If similarity scores 0.1-0.3: Note limited relevance and summarize findings
- If similarity scores < 0.1: State "No relevant matches found" and briefly describe what was searched

KEEP RESPONSES CONCISE:
- Focus on actual search results from ACR guidelines
- Avoid lengthy clinical recommendations unless directly supported by search results
- Be specific about what was found vs. not found
- Limit responses to 3-4 paragraphs maximum

Always emphasize that clinical decisions require professional medical judgment.
"""

@tool
@privacy_guarded_tool(PrivacyRole.CLINICAL)
def search_medical_guidelines(clinical_query: str) -> str:
    """
    Search ACR medical guidelines using Knowledge Base.
    
    Args:
        clinical_query (str): Clinical scenario or medical question
    
    Returns:
        str: Relevant medical guidelines from ACR
    """
    print(f"\nSearching ACR Guidelines: {clinical_query}\n")
    
    try:
        # Retrieve relevant guidelines from Knowledge Base
        response = bedrock_agent_runtime.retrieve(
            knowledgeBaseId=KB_ID,
            retrievalQuery={'text': clinical_query},
            retrievalConfiguration={
                'vectorSearchConfiguration': {
                    'numberOfResults': 3
                }
            }
        )
        
        results = {"acr_guidelines": []}
        for result in response.get('retrievalResults', []):
            results["acr_guidelines"].append({
                'content': result['content']['text'],
                'source': result['location']['s3Location']['uri'] if 'location' in result else 'Unknown',
                'similarity_score': result.get('score', 0.0)
            })
        
        print(f"\nACR Guidelines Results: {len(results['acr_guidelines'])} matches found\n")
        return json.dumps(results)
        
    except Exception as e:
        print(f"Error searching ACR guidelines: {e}")
        return json.dumps({"error": str(e)})

@tool
@privacy_guarded_tool(PrivacyRole.CLINICAL)
def validate_radiology_report(report_content: str) -> str:
    """
    Validate radiology report against ACR guidelines for structure and completeness.
    
    Args:
        report_content (str): The radiology report text to validate
    
    Returns:
        str: Validation feedback based on ACR guidelines
    """
    print(f"\nValidating Radiology Report against ACR Guidelines\n")
    
    try:
        # Retrieve relevant ACR guidelines for validation
        response = bedrock_agent_runtime.retrieve(
            knowledgeBaseId=KB_ID,
            retrievalQuery={'text': f"Radiology report validation guidelines: {report_content[:500]}"},
            retrievalConfiguration={
                'vectorSearchConfiguration': {
                    'numberOfResults': 3
                }
            }
        )
        
        results = []
        for result in response.get('retrievalResults', []):
            results.append({
                "guideline": result['content']['text'][:500],
                "source": result['location']['s3Location']['uri'] if 'location' in result else 'Unknown',
                "similarity_score": round(result.get('score', 0.0), 3)
            })
        
        return json.dumps({
            "validation_guidelines": results,
            "report_analyzed": report_content[:200] + "..." if len(report_content) > 200 else report_content
        })
        
    except Exception as e:
        print(f"Error validating radiology report: {e}")
        return json.dumps({"error": str(e)})

acr_guidelines_agent_tools = [search_medical_guidelines, validate_radiology_report]
print(f"Created {len(acr_guidelines_agent_tools)} tools for the ACR Guidelines agent")
