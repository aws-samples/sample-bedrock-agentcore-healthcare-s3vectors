"""
Medical Billing Gateway Lambda - AgentCore Gateway tool target.

Implements query_medical_billing, calculate_supply_costs, and
check_authorization_requirements tools behind AgentCore Gateway.

Access controlled by Cedar policy:
- query_medical_billing: billing_specialist, clinician, admin
- calculate_supply_costs: billing_specialist, admin
- check_authorization_requirements: billing_specialist, admin
"""

import json
import logging
import os

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize clients
region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
bedrock_client = boto3.client("bedrock-runtime", region_name=region)
s3_vectors_client = boto3.client("s3vectors", region_name=region)

BILLING_VECTOR_BUCKET = os.environ.get("BILLING_VECTOR_BUCKET", "medical-respiratory-billing-bucket")
BILLING_VECTOR_INDEX = os.environ.get("BILLING_VECTOR_INDEX", "respiratory-billing-index")


def _embed_query(text: str) -> list:
    """Generate embedding using Titan Text Embeddings v2."""
    response = bedrock_client.invoke_model(
        modelId="amazon.titan-embed-text-v2:0",
        body=json.dumps({"inputText": text, "dimensions": 1024, "normalize": True}),
    )
    return json.loads(response["body"].read())["embedding"]


def _query_vectors(query_text: str, top_k: int = 10) -> list:
    """Query S3 Vectors and return results with metadata."""
    embedding = _embed_query(query_text)
    response = s3_vectors_client.query_vectors(
        vectorBucketName=BILLING_VECTOR_BUCKET,
        indexName=BILLING_VECTOR_INDEX,
        queryVector={"float32": embedding},
        topK=top_k,
        returnMetadata=True,
        returnDistance=True,
    )

    results = []
    for vector in response.get("vectors", []):
        similarity = 1 - vector.get("distance", 1.0)
        metadata = vector.get("metadata", {})
        results.append({
            "cpt_code": metadata.get("cpt_code", ""),
            "fee_nonrural": metadata.get("fee_nonrural", ""),
            "fee_rural": metadata.get("fee_rural", ""),
            "billing_limits": metadata.get("billing_limits", ""),
            "medical_description": metadata.get("medical_description", ""),
            "prior_auth_required": metadata.get("prior_auth_required", ""),
            "similarity_score": round(similarity, 3),
        })
    return results


def query_billing(billing_query: str) -> dict:
    """Query billing codes and fees."""
    results = _query_vectors(billing_query)
    return {"billing_results": results, "query": billing_query}


def calculate_costs(patient_needs: str) -> dict:
    """Calculate supply costs for patient needs."""
    results = _query_vectors(
        f"medical supplies costs fees {patient_needs}", top_k=15
    )
    # Filter for common essential supply codes
    essential = [r for r in results if r["cpt_code"] and r["fee_nonrural"]]
    return {"supply_costs": essential[:10], "patient_needs": patient_needs}


def check_auth_requirements(supply_list: str) -> dict:
    """Check prior authorization requirements."""
    results = _query_vectors(supply_list, top_k=20)
    pa_items = [r for r in results if r.get("prior_auth_required", "").strip()]
    return {"authorization_required": pa_items, "query": supply_list}


def handler(event, context):
    """Lambda handler for Medical Billing Gateway tools."""
    logger.info(f"Event: {json.dumps(event)}")

    try:
        delimiter = "___"
        original_tool_name = context.client_context.custom["bedrockAgentCoreToolName"]
        tool_name = original_tool_name[
            original_tool_name.index(delimiter) + len(delimiter):
        ]
        logger.info(f"Tool: {tool_name}")

        if tool_name == "query_medical_billing":
            result = query_billing(event.get("billing_query", ""))
        elif tool_name == "calculate_supply_costs":
            result = calculate_costs(event.get("patient_needs", ""))
        elif tool_name == "check_authorization_requirements":
            result = check_auth_requirements(event.get("supply_list", ""))
        else:
            return {"error": f"Unknown tool: {tool_name}"}

        return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}

    except Exception as e:
        logger.error(f"Error: {str(e)}", exc_info=True)
        return {"error": f"Internal error: {str(e)}"}
