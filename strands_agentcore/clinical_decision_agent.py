#!/usr/bin/env python3
"""
Clinical Decision Support Agent using Medical Knowledge Base
Provides evidence-based clinical recommendations using ACR guidelines and FHIR patient data.
"""

import boto3
import json
import os
from strands import tool

# Get AWS account details
region = os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')
sts_client = boto3.client('sts')
account_id = sts_client.get_caller_identity()['Account']

# Initialize AWS clients
bedrock_client = boto3.client('bedrock-runtime', region_name=region)
bedrock_agent_runtime = boto3.client('bedrock-agent-runtime', region_name=region)
s3_vectors_client = boto3.client('s3vectors', region_name=region)

# Knowledge Base configuration
KB_ID = 'GH3NVO7VB1'
KB_MODEL_ARN = 'arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0'

print(f"Region: {region}")
print(f"Account ID: {account_id}")

clinical_decision_agent_name = 'Clinical-decision-support-agent-strands'
clinical_decision_agent_description = "Clinical decision support using medical knowledge base with Strands framework"
clinical_decision_agent_instruction = """
You are a clinical decision support agent that searches medical knowledge bases and patient databases.

CORE FUNCTION:
1. Use search_medical_guidelines to find relevant medical guidelines
2. Use find_relevant_cases to find similar patient cases
3. Report what was actually found in the searches

RESPONSE FORMAT:
- If similarity scores > 0.3: Provide specific details from the found cases/guidelines
- If similarity scores 0.1-0.3: Note limited relevance and summarize findings
- If similarity scores < 0.1: State "No relevant matches found" and briefly describe what was searched

KEEP RESPONSES CONCISE:
- Focus on actual search results, not general medical knowledge
- Avoid lengthy clinical recommendations unless directly supported by search results
- Be specific about what was found vs. not found
- Limit responses to 3-4 paragraphs maximum

Always emphasize that clinical decisions require professional medical judgment.
"""

@tool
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
def find_relevant_cases(clinical_scenario: str) -> str:
    """
    Find relevant patient cases for clinical decision support.
    
    Args:
        clinical_scenario (str): Clinical scenario description
    
    Returns:
        str: Relevant patient cases with outcomes
    """
    print(f"\nFinding Relevant Cases: {clinical_scenario}\n")
    
    try:
        # Generate embedding for the clinical scenario
        embedding_response = bedrock_client.invoke_model(
            modelId='amazon.titan-embed-text-v2:0',
            body=json.dumps({"inputText": clinical_scenario, "dimensions": 1024, "normalize": True})
        )
        embedding_data = json.loads(embedding_response['body'].read())
        query_embedding = embedding_data['embedding']
        
        # Query FHIR patients
        response = s3_vectors_client.query_vectors(
            vectorBucketName='medical-fhir-data-bucket',
            indexName='fhir-data-index',
            queryVector={"float32": query_embedding},
            topK=3,
            returnMetadata=True,
            returnDistance=True
        )
        
        results = []
        for vector in response.get('vectors', []):
            similarity_score = 1 - vector.get('distance', 1.0)  # Convert distance to similarity
            metadata = vector.get('metadata', {})
            results.append({
                'patient_id': vector.get('key', ''),
                'clinical_summary': metadata.get('content', ''),
                'treatments': metadata.get('content', ''),
                'similarity_score': similarity_score
            })
        
        print(f"\nRelevant Cases Results: {results}\n")
        return json.dumps(results)
        
    except Exception as e:
        print(f"Error finding relevant cases: {e}")
        return json.dumps({"error": str(e)})

# Create list of tools
@tool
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

clinical_decision_agent_tools = [search_medical_guidelines, find_relevant_cases, validate_radiology_report]
print(f"Created {len(clinical_decision_agent_tools)} tools for the Clinical Decision Support agent")
