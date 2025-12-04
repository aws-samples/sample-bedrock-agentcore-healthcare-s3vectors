"""Agent client that switches between local and AgentCore deployment."""

import os
import boto3
import json
import uuid
from typing import Dict, Any

class HealthcareAgentClient:
    """Client that can use either local agents or AgentCore deployment."""
    
    def __init__(self):
        self.mode = os.getenv('AGENT_MODE', 'local')
        self.agent_arn = os.getenv('AGENTCORE_ARN', '')
        self.region = os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        
        if self.mode == 'agentcore':
            self.bedrock_client = boto3.client("bedrock-agentcore", region_name=self.region)
        else:
            # Import local agents only when needed
            import sys
            sys.path.append('strands_agentcore')
            from medical_supervisor_orchestrator import medical_supervisor
            self.local_agent = medical_supervisor
    
    def query(self, prompt: str) -> str:
        """Query healthcare agents - local or AgentCore."""
        if self.mode == 'agentcore':
            return self._query_agentcore(prompt)
        else:
            return self._query_local(prompt)
    
    def _query_local(self, prompt: str) -> str:
        """Query local Strands agents."""
        return self.local_agent(prompt)
    
    def _query_agentcore(self, prompt: str) -> str:
        """Query AgentCore deployment."""
        try:
            runtime_session_id = str(uuid.uuid4())
            
            response = self.bedrock_client.invoke_agent_runtime(
                agentRuntimeArn=self.agent_arn,
                qualifier="DEFAULT",
                runtimeSessionId=runtime_session_id,
                payload=json.dumps({"prompt": prompt}),
            )
            
            # Handle streaming response
            if "text/event-stream" in response.get("contentType", ""):
                result_text = ""
                for line in response["response"].iter_lines(chunk_size=1):
                    if line:
                        line = line.decode("utf-8")
                        if line.startswith("data: "):
                            try:
                                data = json.loads(line[6:])
                                if "chunk" in data and "bytes" in data["chunk"]:
                                    chunk_text = data["chunk"]["bytes"].decode("utf-8")
                                    result_text += chunk_text
                            except:
                                continue
                return result_text
            else:
                # Handle non-streaming response
                return response.get("response", "No response from AgentCore")
                
        except Exception as e:
            return f"AgentCore error: {str(e)}"
    
    def get_mode(self) -> str:
        """Get current execution mode."""
        return self.mode
