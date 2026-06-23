"""
ACR Guidelines Gateway Lambda - AgentCore Gateway tool target.

Implements search_medical_guidelines and validate_radiology_report tools
behind AgentCore Gateway for Cedar policy enforcement.

This Lambda is invoked by AgentCore Gateway after JWT validation and
Cedar policy evaluation. The user's role must match the Cedar permit
statements in gateway/policies/healthcare.cedar.
"""

import json
import logging
import os

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize clients at module level (reused across invocations)
region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
bedrock_agent_runtime = boto3.client("bedrock-agent-runtime", region_name=region)
KNOWLEDGE_BASE_ID = os.environ.get("KNOWLEDGE_BASE_ID", "")


def search_guidelines(clinical_query: str) -> dict:
    """Search ACR guidelines via Bedrock Knowledge Base."""
    if not KNOWLEDGE_BASE_ID:
        return {"error": "KNOWLEDGE_BASE_ID not configured"}

    response = bedrock_agent_runtime.retrieve(
        knowledgeBaseId=KNOWLEDGE_BASE_ID,
        retrievalQuery={"text": clinical_query},
        retrievalConfiguration={
            "vectorSearchConfiguration": {"numberOfResults": 3}
        },
    )

    results = []
    for result in response.get("retrievalResults", []):
        results.append({
            "content": result["content"]["text"][:1000],
            "source": result.get("location", {}).get("s3Location", {}).get("uri", "Unknown"),
            "score": round(result.get("score", 0.0), 3),
        })

    return {"guidelines": results, "query": clinical_query}


def validate_report(report_content: str) -> dict:
    """Validate radiology report against ACR guidelines."""
    if not KNOWLEDGE_BASE_ID:
        return {"error": "KNOWLEDGE_BASE_ID not configured"}

    query = f"Radiology report validation guidelines: {report_content[:500]}"
    response = bedrock_agent_runtime.retrieve(
        knowledgeBaseId=KNOWLEDGE_BASE_ID,
        retrievalQuery={"text": query},
        retrievalConfiguration={
            "vectorSearchConfiguration": {"numberOfResults": 3}
        },
    )

    guidelines = []
    for result in response.get("retrievalResults", []):
        guidelines.append({
            "guideline": result["content"]["text"][:500],
            "source": result.get("location", {}).get("s3Location", {}).get("uri", "Unknown"),
            "score": round(result.get("score", 0.0), 3),
        })

    return {
        "validation_guidelines": guidelines,
        "report_analyzed": report_content[:200],
    }


def handler(event, context):
    """Lambda handler for ACR Guidelines Gateway tools."""
    logger.info(f"Event: {json.dumps(event)}")

    try:
        # Extract tool name from Lambda context (Gateway passes it here)
        delimiter = "___"
        original_tool_name = context.client_context.custom["bedrockAgentCoreToolName"]
        tool_name = original_tool_name[
            original_tool_name.index(delimiter) + len(delimiter):
        ]
        logger.info(f"Tool: {tool_name}")

        if tool_name == "search_medical_guidelines":
            clinical_query = event.get("clinical_query", "")
            result = search_guidelines(clinical_query)
        elif tool_name == "validate_radiology_report":
            report_content = event.get("report_content", "")
            result = validate_report(report_content)
        else:
            return {"error": f"Unknown tool: {tool_name}"}

        return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}

    except Exception as e:
        logger.error(f"Error: {str(e)}", exc_info=True)
        return {"error": f"Internal error: {str(e)}"}
