import boto3
import json
import os
from typing import Dict, Any
from strands import Agent, tool
from strands.models import BedrockModel
from .privacy_middleware import PrivacyRole, privacy_guarded_tool

# Get AWS account information
sts_client = boto3.client('sts')
account_id = sts_client.get_caller_identity()['Account']
region = boto3.Session().region_name or os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')

# S3 Vectors configuration
FHIR_VECTOR_BUCKET = os.environ.get('FHIR_VECTOR_BUCKET', 'medical-fhir-data-bucket')
FHIR_VECTOR_INDEX = os.environ.get('FHIR_VECTOR_INDEX', 'fhir-data-index')
bedrock_client = boto3.client('bedrock-runtime', region_name=region)
s3_vectors_client = boto3.client('s3vectors', region_name=region)

print(f"Region: {region}")
print(f"Account ID: {account_id}")

patient_similarity_agent_name = 'Patient-similarity-agent-strands'
patient_similarity_agent_description = "Patient similarity analysis using FHIR data with Strands framework"
patient_similarity_agent_instruction = """
You are a patient similarity search agent that finds similar cases in the FHIR database.

CORE FUNCTION:
1. Use find_similar_patients to search the FHIR patient database
2. Report actual similarity scores and patient details found
3. Be concise about what was found vs. not found

RESPONSE FORMAT:
- If similarity scores > 0.3: Provide specific patient details
- If similarity scores 0.1-0.3: Note limited similarity and basic findings  
- If similarity scores < 0.1: State "No similar patients found"

KEEP RESPONSES BRIEF:
- Focus on actual search results only
- Avoid lengthy clinical recommendations
- Limit to 2-3 paragraphs maximum
- State what patients were actually found with their similarity scores

Do not provide extensive clinical insights unless directly supported by high-similarity matches.
"""

@tool
@privacy_guarded_tool(PrivacyRole.SIMILARITY)
def find_similar_patients(patient_query: str) -> str:
    """
    Find similar patients from FHIR database using S3 Vectors.
    
    Args:
        patient_query (str): Patient characteristics or clinical description
    
    Returns:
        str: Similar patient records with similarity scores
    """
    print(f"\nFinding Similar Patients: {patient_query}\n")
    
    try:
        # Generate embedding for the patient query
        embedding_response = bedrock_client.invoke_model(
            modelId='amazon.titan-embed-text-v2:0',
            body=json.dumps({"inputText": patient_query, "dimensions": 1024, "normalize": True})
        )
        embedding_data = json.loads(embedding_response['body'].read())
        query_embedding = embedding_data['embedding']
        
        # Query S3 Vectors
        response = s3_vectors_client.query_vectors(
            vectorBucketName=FHIR_VECTOR_BUCKET,
            indexName=FHIR_VECTOR_INDEX,
            queryVector={"float32": query_embedding},
            topK=5,
            returnMetadata=True,
            returnDistance=True
        )
        
        results = []
        for vector in response.get('vectors', []):
            similarity_score = 1 - vector.get('distance', 1.0)  # Convert distance to similarity
            metadata = vector.get('metadata', {})
            results.append({
                'patient_id': metadata.get('patient_id', ''),
                'demographics': metadata.get('demographics', ''),
                'conditions': metadata.get('conditions', ''),
                'medications': metadata.get('medications', ''),
                'similarity_score': similarity_score
            })
        
        print(f"\nSimilar Patients Results: {results}\n")
        return json.dumps(results)
        
    except Exception as e:
        print(f"Error finding similar patients: {e}")
        return json.dumps({"error": str(e)})

# Create list of tools
patient_similarity_agent_tools = [find_similar_patients]
print(f"Created {len(patient_similarity_agent_tools)} tools for the Patient Similarity agent")

# Create Bedrock model for Strands
model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    region_name=region,
    temperature=0.1,
    streaming=False
)
