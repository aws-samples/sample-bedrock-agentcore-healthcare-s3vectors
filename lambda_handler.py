"""AWS Lambda handler for Healthcare AI AgentCore with Memory support."""

import json
import logging
import uuid
from typing import Any, Dict

from fastapi import FastAPI
import uvicorn

from strands_agentcore.medical_supervisor_orchestrator import create_medical_supervisor

app = FastAPI()
logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """AWS Lambda handler using healthcare agents with memory.

    Expects event payload:
        {
            "prompt": "clinical query text",
            "sessionId": "optional-session-id",
            "actorId": "optional-user-id"
        }

    The sessionId maintains conversation continuity (STM).
    The actorId identifies the clinician for cross-session memory (LTM).
    """
    try:
        prompt = event.get("prompt", "")
        if not prompt:
            return {"statusCode": 400, "body": json.dumps({"error": "No prompt provided"})}

        # Extract session context from payload
        session_id = event.get("sessionId") or event.get("runtimeSessionId") or str(uuid.uuid4())
        actor_id = event.get("actorId", "anonymous")

        # Create supervisor with memory bound to this session
        supervisor = create_medical_supervisor(
            actor_id=actor_id,
            session_id=session_id,
            use_memory=True,
        )

        # Invoke the supervisor
        response = supervisor(prompt)

        # Extract text from AgentResult
        if hasattr(response, "message"):
            response_text = response.message
        elif hasattr(response, "content"):
            response_text = response.content
        elif hasattr(response, "text"):
            response_text = response.text
        else:
            response_text = str(response)

        return {
            "statusCode": 200,
            "body": json.dumps({
                "response": response_text,
                "sessionId": session_id,
                "service": "healthcare-ai",
            }),
        }
    except Exception as e:
        logger.error(f"Error: {str(e)}", exc_info=True)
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
