"""AWS Lambda handler for Healthcare AI AgentCore."""

import json
import logging
from typing import Any, Dict
from fastapi import FastAPI
import uvicorn

# Import existing healthcare agents
from strands_agentcore.medical_supervisor_orchestrator import medical_supervisor

app = FastAPI()
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """AWS Lambda handler using existing healthcare agents."""
    try:
        prompt = event.get("prompt", "")
        if not prompt:
            return {"statusCode": 400, "body": json.dumps({"error": "No prompt provided"})}
        
        # Use existing medical supervisor orchestrator
        response = medical_supervisor(prompt)
        
        # Extract text from AgentResult if needed
        if hasattr(response, 'content'):
            response_text = response.content
        elif hasattr(response, 'text'):
            response_text = response.text
        else:
            response_text = str(response)
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "response": response_text,
                "service": "healthcare-ai"
            })
        }
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}

@app.post("/invocations")
async def invoke_handler(request: dict):
    return handler(request, None)

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.get("/ping")
async def ping():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8080)
