import boto3
import json
import os
from typing import Dict, Any
from strands import Agent, tool
from strands.models import BedrockModel

# Get AWS account information
sts_client = boto3.client('sts')
account_id = sts_client.get_caller_identity()['Account']
region = boto3.Session().region_name or os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')

# S3 Vectors configuration
BILLING_VECTOR_BUCKET = os.environ.get('BILLING_VECTOR_BUCKET', 'medical-respiratory-billing-bucket')
BILLING_VECTOR_INDEX = os.environ.get('BILLING_VECTOR_INDEX', 'respiratory-billing-index')

# Initialize AWS clients
bedrock_client = boto3.client('bedrock-runtime', region_name=region)
s3_vectors_client = boto3.client('s3vectors', region_name=region)

print(f"Region: {region}")
print(f"Account ID: {account_id}")

medical_billing_agent_name = 'Medical-billing-agent-strands'
medical_billing_agent_description = "Medical billing and supply cost analysis with Strands framework"
medical_billing_agent_instruction = """
You are a medical billing specialist that provides accurate CPT codes, fees, and coverage information.

CORE FUNCTION:
1. Use query_medical_billing to search billing codes and fees
2. Provide specific CPT codes, costs, and coverage limits
3. Flag prior authorization requirements
4. Use execute_billing_calculation for precise cost computations

WHEN TO USE CODE INTERPRETER (execute_billing_calculation):
- Calculating monthly/annual costs from per-unit fees and quantities
- Comparing costs across multiple supply options
- Projecting costs with inflation or quantity adjustments
- Aggregating multiple CPT codes into a total treatment cost
- Any arithmetic beyond simple single-step calculations

Example: To calculate annual COPD supply costs:
  execute_billing_calculation('''
  sterile_water_fee = 0.41
  sterile_water_limit = 100  # per 30 days
  monthly_cost = sterile_water_fee * sterile_water_limit
  annual_cost = monthly_cost * 12
  print(f"Monthly: ${monthly_cost:.2f}, Annual: ${annual_cost:.2f}")
  ''')

RESPONSE FORMAT:
- List specific CPT codes with exact fees
- Include coverage limits and restrictions
- Note prior authorization requirements (PA/EPA)
- Provide monthly cost estimates when relevant (use code interpreter for accuracy)
- Explain billing modifiers (NU, RR, MS, etc.)

SPECIALIZATIONS:
- COPD supplies (nebulizers, oxygen equipment)
- Sleep apnea equipment (CPAP, masks)
- Home oxygen therapy
- Respiratory therapy supplies
- Prior authorization guidance

KEEP RESPONSES PRACTICAL:
- Focus on actionable billing information
- Include Washington State HCA fee schedules
- Highlight cost-saving opportunities
- Warn about coverage limits

Always emphasize that billing codes require proper medical documentation and provider authorization.
"""

@tool
def query_medical_billing(billing_query: str) -> str:
    """
    Query medical billing codes, fees, and coverage information from S3 Vectors.
    
    Args:
        billing_query (str): Medical supply or condition query
    
    Returns:
        str: Relevant CPT codes, fees, and coverage details
    """
    print(f"\nQuerying Medical Billing: {billing_query}\n")
    
    try:
        # Generate embedding for the billing query
        embedding_response = bedrock_client.invoke_model(
            modelId='amazon.titan-embed-text-v2:0',
            body=json.dumps({"inputText": billing_query, "dimensions": 1024, "normalize": True})
        )
        embedding_data = json.loads(embedding_response['body'].read())
        query_embedding = embedding_data['embedding']
        
        # Query S3 Vectors for respiratory billing data
        response = s3_vectors_client.query_vectors(
            vectorBucketName=BILLING_VECTOR_BUCKET,
            indexName=BILLING_VECTOR_INDEX,
            queryVector={"float32": query_embedding},
            topK=10,
            returnMetadata=True,
            returnDistance=True
        )
        
        results = []
        for vector in response.get('vectors', []):
            similarity_score = 1 - vector.get('distance', 1.0)  # Convert distance to similarity
            metadata = vector.get('metadata', {})
            results.append({
                'cpt_code': metadata.get('cpt_code', ''),
                'modifier1': metadata.get('modifier1', ''),
                'modifier2': metadata.get('modifier2', ''),
                'fee_nonrural': metadata.get('fee_nonrural', ''),
                'fee_rural': metadata.get('fee_rural', ''),
                'prior_auth_required': metadata.get('prior_auth_required', ''),
                'status': metadata.get('status', ''),
                'billing_limits': metadata.get('billing_limits', ''),
                'medical_description': metadata.get('medical_description', ''),
                'medical_use': metadata.get('medical_use', ''),
                'clinical_context': metadata.get('clinical_context', ''),
                'similarity_score': similarity_score
            })
        
        print(f"\nMedical Billing Results: {results}\n")
        return json.dumps(results)
        
    except Exception as e:
        print(f"Error querying medical billing: {e}")
        return json.dumps({"error": str(e)})

@tool
def calculate_supply_costs(patient_needs: str) -> str:
    """
    Calculate comprehensive medical supply costs based on patient needs.
    
    Args:
        patient_needs (str): Patient's condition and supply requirements
    
    Returns:
        str: Detailed cost breakdown for medical supplies
    """
    print(f"\nCalculating Supply Costs: {patient_needs}\n")
    
    # Standard medical supply query
    supply_query = "medical supplies nebulizer oxygen therapy sterile water tubing masks"
    
    try:
        # Generate embedding for medical supplies
        embedding_response = bedrock_client.invoke_model(
            modelId='amazon.titan-embed-text-v2:0',
            body=json.dumps({"inputText": supply_query, "dimensions": 1024, "normalize": True})
        )
        embedding_data = json.loads(embedding_response['body'].read())
        query_embedding = embedding_data['embedding']
        
        # Query for medical supplies
        response = s3_vectors_client.query_vectors(
            vectorBucketName=BILLING_VECTOR_BUCKET,
            indexName=BILLING_VECTOR_INDEX,
            queryVector={"float32": query_embedding},
            topK=15,
            returnMetadata=True,
            returnDistance=True
        )
        
        # Filter for essential medical supplies
        essential_codes = ['A4216', 'A4217', 'A7000', 'A7003', 'A7006', 'A7007', 'E0424', 'A4616']
        medical_supplies = []
        
        for vector in response.get('vectors', []):
            metadata = vector.get('metadata', {})
            cpt_code = metadata.get('cpt_code', '')
            if cpt_code in essential_codes:
                similarity_score = 1 - vector.get('distance', 1.0)
                medical_supplies.append({
                    'cpt_code': cpt_code,
                    'fee_nonrural': metadata.get('fee_nonrural', ''),
                    'billing_limits': metadata.get('billing_limits', ''),
                    'medical_description': metadata.get('medical_description', ''),
                    'prior_auth_required': metadata.get('prior_auth_required', ''),
                    'similarity_score': similarity_score
                })
        
        print(f"\nSupply Cost Results: {medical_supplies}\n")
        return json.dumps(medical_supplies)
        
    except Exception as e:
        print(f"Error calculating supply costs: {e}")
        return json.dumps({"error": str(e)})

@tool
def check_authorization_requirements(supply_list: str) -> str:
    """
    Check which medical supplies require prior authorization.
    
    Args:
        supply_list (str): List of medical supplies or CPT codes
    
    Returns:
        str: Prior authorization requirements and guidance
    """
    print(f"\nChecking Authorization Requirements: {supply_list}\n")
    
    try:
        # Generate embedding for the supply list
        embedding_response = bedrock_client.invoke_model(
            modelId='amazon.titan-embed-text-v2:0',
            body=json.dumps({"inputText": supply_list, "dimensions": 1024, "normalize": True})
        )
        embedding_data = json.loads(embedding_response['body'].read())
        query_embedding = embedding_data['embedding']
        
        # Query for supplies with prior auth requirements
        response = s3_vectors_client.query_vectors(
            vectorBucketName=BILLING_VECTOR_BUCKET,
            indexName=BILLING_VECTOR_INDEX,
            queryVector={"float32": query_embedding},
            topK=20,
            returnMetadata=True,
            returnDistance=True
        )
        
        # Filter for items requiring prior authorization
        pa_required = []
        for vector in response.get('vectors', []):
            metadata = vector.get('metadata', {})
            prior_auth = metadata.get('prior_auth_required', '')
            if prior_auth and prior_auth.strip():  # Has PA requirement
                similarity_score = 1 - vector.get('distance', 1.0)
                pa_required.append({
                    'cpt_code': metadata.get('cpt_code', ''),
                    'prior_auth_required': prior_auth,
                    'fee_nonrural': metadata.get('fee_nonrural', ''),
                    'medical_description': metadata.get('medical_description', ''),
                    'billing_limits': metadata.get('billing_limits', ''),
                    'similarity_score': similarity_score
                })
        
        print(f"\nAuthorization Requirements Results: {pa_required}\n")
        return json.dumps(pa_required)
        
    except Exception as e:
        print(f"Error checking authorization requirements: {e}")
        return json.dumps({"error": str(e)})

# Create list of tools
medical_billing_agent_tools = [
    query_medical_billing, 
    calculate_supply_costs, 
    check_authorization_requirements
]
print(f"Created {len(medical_billing_agent_tools)} tools for the Medical Billing agent")

# Create Bedrock model for Strands
model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    region_name=region,
    temperature=0.1,
    streaming=False
)
