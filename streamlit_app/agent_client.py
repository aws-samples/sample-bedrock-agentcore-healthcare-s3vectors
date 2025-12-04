"""Agent client that switches between local and AgentCore deployment."""

import os
import boto3
import json
import uuid
from typing import Dict, Any, Iterator

class HealthcareAgentClient:
    """Client that can use either local agents or AgentCore deployment."""
    
    def __init__(self):
        self.mode = os.getenv('AGENT_MODE', 'local')
        self.agent_arn = os.getenv('AGENTCORE_ARN', '')
        self.region = os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        
        if self.mode == 'agentcore':
            self.bedrock_client = boto3.client('bedrock-agentcore', region_name=self.region)
        else:
            try:
                from strands_agentcore.medical_supervisor_orchestrator import medical_supervisor
                self.local_agent = medical_supervisor
            except ImportError:
                self.local_agent = None
    
    def query(self, prompt: str, session_id: str = None) -> str:
        """Query healthcare agents - local or AgentCore."""
        if self.mode == 'agentcore':
            return self._query_agentcore(prompt, session_id)
        else:
            return self._query_local(prompt)
    
    def _query_local(self, prompt: str) -> str:
        """Query local Strands agents."""
        if self.local_agent:
            return self.local_agent(prompt)
        return "Local agent not available. Please check your local setup."
    
    def _query_agentcore(self, prompt: str, session_id: str = None) -> str:
        """Query AgentCore deployment using correct API."""
        if not self.agent_arn:
            return "AgentCore ARN not configured. Please set AGENTCORE_ARN environment variable."
        
        if not session_id:
            session_id = str(uuid.uuid4())
        
        try:
            response = self.bedrock_client.invoke_agent_runtime(
                agentRuntimeArn=self.agent_arn,
                qualifier="DEFAULT",
                runtimeSessionId=session_id,
                payload=json.dumps({"prompt": prompt})
            )
            
            # Handle response based on content type
            content_type = response.get('contentType', '')
            
            if "text/event-stream" in content_type:
                # Handle streaming response
                full_response = ""
                for line in response["response"].iter_lines(chunk_size=1):
                    if line:
                        line = line.decode("utf-8")
                        if line.startswith("data: "):
                            data = line[6:]
                            try:
                                chunk_data = json.loads(data)
                                if isinstance(chunk_data, dict) and "role" in chunk_data and "content" in chunk_data:
                                    content = chunk_data["content"]
                                    if isinstance(content, list) and len(content) > 0:
                                        if isinstance(content[0], dict) and "text" in content[0]:
                                            full_response += content[0]["text"]
                            except json.JSONDecodeError:
                                continue
                return full_response
            else:
                # Handle non-streaming response
                response_obj = response.get("response")
                if hasattr(response_obj, "read"):
                    content = response_obj.read()
                    if isinstance(content, bytes):
                        content = content.decode("utf-8")
                    
                    try:
                        response_data = json.loads(content)
                        if isinstance(response_data, dict):
                            if "result" in response_data:
                                actual_data = response_data["result"]
                            else:
                                actual_data = response_data
                            
                            # Handle the response format from lambda_handler
                            if "body" in actual_data:
                                body_data = json.loads(actual_data["body"])
                                if "response" in body_data:
                                    return body_data["response"]
                            
                            # Extract text from the nested structure
                            if "role" in actual_data and "content" in actual_data:
                                content_list = actual_data["content"]
                                if isinstance(content_list, list) and len(content_list) > 0:
                                    if isinstance(content_list[0], dict) and "text" in content_list[0]:
                                        return content_list[0]["text"]
                        return str(response_data)
                    except json.JSONDecodeError:
                        return content
                
                return "No response content"
                
        except Exception as e:
            return f"AgentCore error: {str(e)}"
    
    def get_mode(self) -> str:
        """Get current execution mode."""
        return self.mode
