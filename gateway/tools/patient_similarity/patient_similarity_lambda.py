"""
Patient Similarity Gateway Lambda - AgentCore Gateway tool target.

Implements find_similar_patients tool behind AgentCore Gateway.

Access controlled by Cedar policy:
- find_similar_patients: clinician, admin only
"""

import json
import logging
import os

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
bedrock_client = boto3.client("bedrock-runtime", region_name=region)
s3_vectors_client = boto3.client("s3vectors", region_name=region)

FHIR_VECTOR_BUCKET = os.environ.get("FHIR_VECTOR_BUCKET", "medical-fhir-data-bucket")
FHIR_VECTOR_INDEX = os.environ.get("FHIR_VECTOR_INDEX", "fhir-data-index")


def handler(event, context):
    """Lambda handler for Patient Similarity Gateway tool."""
    logger.info(f"Event: {json.dumps(event)}")

    try:
        delimiter = "___"
        original_tool_name = context.client_context.custom["bedrockAgentCoreToolName"]
        tool_name = original_tool_name[
            original_tool_name.index(delimiter) + len(delimiter):
        ]

        if tool_name != "find_similar_patients":
            return {"error": f"Unknown tool: {tool_name}"}

        patient_query = event.get("patient_query", "")

        # Generate embedding
        embedding_response = bedrock_client.invoke_model(
            modelId="amazon.titan-embed-text-v2:0",
            body=json.dumps({"inputText": patient_query, "dimensions": 1024, "normalize": True}),
        )
        query_embedding = json.loads(embedding_response["body"].read())["embedding"]

        # Query S3 Vectors
        response = s3_vectors_client.query_vectors(
            vectorBucketName=FHIR_VECTOR_BUCKET,
            indexName=FHIR_VECTOR_INDEX,
            queryVector={"float32": query_embedding},
            topK=5,
            returnMetadata=True,
            returnDistance=True,
        )

        results = []
        for vector in response.get("vectors", []):
            similarity = 1 - vector.get("distance", 1.0)
            metadata = vector.get("metadata", {})
            results.append({
                "patient_id": metadata.get("patient_id", ""),
                "demographics": metadata.get("demographics", ""),
                "conditions": metadata.get("conditions", ""),
                "medications": metadata.get("medications", ""),
                "similarity_score": round(similarity, 3),
            })

        result = {"similar_patients": results, "query": patient_query}
        return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}

    except Exception as e:
        logger.error(f"Error: {str(e)}", exc_info=True)
        return {"error": f"Internal error: {str(e)}"}
