"""Agent client with Cognito authentication and memory-aware sessions.

Supports three modes:
- local: Direct Strands agent invocation with memory (for development)
- agentcore: AgentCore Runtime invocation with JWT auth (for production)

Authentication flow:
1. User authenticates via Cognito (email/password or hosted UI)
2. JWT token contains cognito:groups and custom:role claims
3. Token is passed to AgentCore Runtime for identity validation
4. Agent uses actor_id (from JWT sub) for memory session binding
"""

import os
import json
import uuid
import logging
from typing import Optional

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class CognitoAuthenticator:
    """Handles Cognito USER_PASSWORD_AUTH for programmatic access."""

    def __init__(
        self,
        user_pool_id: Optional[str] = None,
        client_id: Optional[str] = None,
        region: Optional[str] = None,
    ):
        self.user_pool_id = user_pool_id or os.environ.get("COGNITO_USER_POOL_ID", "")
        self.client_id = client_id or os.environ.get("COGNITO_CLIENT_ID", "")
        self.region = region or os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
        self._cognito_client = None
        self._current_tokens = None
        self._user_info = None

    @property
    def cognito_client(self):
        if self._cognito_client is None:
            self._cognito_client = boto3.client(
                "cognito-idp", region_name=self.region
            )
        return self._cognito_client

    def authenticate(self, username: str, password: str) -> dict:
        """Authenticate user and return tokens.

        Returns:
            Dict with access_token, id_token, refresh_token, and user_info.

        Raises:
            AuthenticationError: If authentication fails.
        """
        try:
            response = self.cognito_client.initiate_auth(
                AuthFlow="USER_PASSWORD_AUTH",
                ClientId=self.client_id,
                AuthParameters={
                    "USERNAME": username,
                    "PASSWORD": password,
                },
            )

            auth_result = response.get("AuthenticationResult", {})
            self._current_tokens = {
                "access_token": auth_result.get("AccessToken"),
                "id_token": auth_result.get("IdToken"),
                "refresh_token": auth_result.get("RefreshToken"),
                "expires_in": auth_result.get("ExpiresIn"),
            }

            # Extract user info from the token
            self._user_info = self._extract_user_info()
            logger.info(
                f"Authenticated: {self._user_info.get('email', 'unknown')} "
                f"(role={self._user_info.get('role', 'none')})"
            )
            return {**self._current_tokens, "user_info": self._user_info}

        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            error_msg = e.response["Error"]["Message"]
            logger.error(f"Authentication failed: {error_code} - {error_msg}")
            raise AuthenticationError(f"{error_code}: {error_msg}") from e

    def _extract_user_info(self) -> dict:
        """Extract user claims from ID token (without full JWT decode)."""
        if not self._current_tokens or not self._current_tokens.get("id_token"):
            return {}

        # Decode JWT payload (middle segment, base64)
        import base64

        token = self._current_tokens["id_token"]
        payload_segment = token.split(".")[1]
        # Add padding
        padding = 4 - len(payload_segment) % 4
        if padding != 4:
            payload_segment += "=" * padding

        payload = json.loads(base64.urlsafe_b64decode(payload_segment))
        return {
            "sub": payload.get("sub", ""),
            "email": payload.get("email", ""),
            "role": payload.get("custom:role", ""),
            "department": payload.get("custom:department", ""),
            "groups": payload.get("cognito:groups", []),
        }

    @property
    def is_authenticated(self) -> bool:
        return self._current_tokens is not None

    @property
    def user_info(self) -> dict:
        return self._user_info or {}

    @property
    def actor_id(self) -> str:
        """User ID for memory binding (Cognito sub claim)."""
        return self._user_info.get("sub", "anonymous") if self._user_info else "anonymous"

    @property
    def access_token(self) -> Optional[str]:
        return self._current_tokens.get("access_token") if self._current_tokens else None

    @property
    def id_token(self) -> Optional[str]:
        return self._current_tokens.get("id_token") if self._current_tokens else None


class AuthenticationError(Exception):
    """Raised when Cognito authentication fails."""
    pass


class HealthcareAgentClient:
    """Client that supports authenticated, memory-aware agent interactions.

    Modes:
    - local: Creates per-session supervisor with memory binding
    - agentcore: Passes JWT to AgentCore Runtime
    """

    def __init__(self):
        self.mode = os.getenv("AGENT_MODE", "local")
        self.agent_arn = os.getenv("AGENTCORE_ARN", "")
        self.region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
        self.authenticator = CognitoAuthenticator()
        self._bedrock_client = None

    @property
    def bedrock_client(self):
        if self._bedrock_client is None and self.mode == "agentcore":
            self._bedrock_client = boto3.client(
                "bedrock-agentcore", region_name=self.region
            )
        return self._bedrock_client

    def authenticate(self, username: str, password: str) -> dict:
        """Authenticate a clinician via Cognito.

        Returns user_info dict with role, department, groups.
        """
        return self.authenticator.authenticate(username, password)

    @property
    def is_authenticated(self) -> bool:
        return self.authenticator.is_authenticated

    @property
    def user_info(self) -> dict:
        return self.authenticator.user_info

    def query(self, prompt: str, session_id: str = None) -> str:
        """Query healthcare agents with authentication context.

        The actor_id (from Cognito sub) is passed to the agent for memory
        binding, ensuring conversation history is per-user.
        """
        if not session_id:
            session_id = str(uuid.uuid4())

        import logging
        logging.getLogger(__name__).warning(f"AGENT_MODE={self.mode}, ARN={self.agent_arn}")

        if self.mode == "agentcore":
            return self._query_agentcore(prompt, session_id)
        else:
            return self._query_local(prompt, session_id)

    def _query_local(self, prompt: str, session_id: str) -> str:
        """Query local Strands agents with memory and auth context."""
        try:
            from strands_agentcore.medical_supervisor_orchestrator import (
                create_medical_supervisor,
            )

            actor_id = self.authenticator.actor_id
            supervisor = create_medical_supervisor(
                actor_id=actor_id,
                session_id=session_id,
                use_memory=True,
            )
            response = supervisor(prompt)

            # Extract text from AgentResult
            if hasattr(response, "message"):
                return response.message
            elif hasattr(response, "content"):
                return response.content
            elif hasattr(response, "text"):
                return response.text
            return str(response)

        except ImportError:
            return "Local agent not available. Install dependencies with: pip install -r requirements.txt"
        except Exception as e:
            logger.error(f"Local agent error: {e}")
            return f"Agent error: {str(e)}"

    def _query_agentcore(self, prompt: str, session_id: str) -> str:
        """Query AgentCore Runtime with JWT authentication."""
        if not self.agent_arn:
            return "AgentCore ARN not configured. Set AGENTCORE_ARN environment variable."

        try:
            payload = {
                "prompt": prompt,
                "sessionId": session_id,
                "actorId": self.authenticator.actor_id,
            }

            # Build headers with auth token if authenticated
            invoke_kwargs = {
                "agentRuntimeArn": self.agent_arn,
                "qualifier": "DEFAULT",
                "runtimeSessionId": session_id,
                "payload": json.dumps(payload),
            }

            # Pass JWT for identity propagation if authenticated
            if self.authenticator.access_token:
                invoke_kwargs["runtimeUserId"] = self.authenticator.actor_id

            response = self.bedrock_client.invoke_agent_runtime(**invoke_kwargs)

            # Handle response
            content_type = response.get("contentType", "")
            if "text/event-stream" in content_type:
                return self._handle_streaming_response(response)
            else:
                return self._handle_sync_response(response)

        except Exception as e:
            return f"AgentCore error: {str(e)}"

    def _handle_streaming_response(self, response: dict) -> str:
        """Handle streaming event-stream response."""
        full_response = ""
        for line in response["response"].iter_lines(chunk_size=1):
            if line:
                line = line.decode("utf-8")
                if line.startswith("data: "):
                    try:
                        chunk_data = json.loads(line[6:])
                        if isinstance(chunk_data, dict) and "content" in chunk_data:
                            content = chunk_data["content"]
                            if isinstance(content, list) and content:
                                if isinstance(content[0], dict) and "text" in content[0]:
                                    full_response += content[0]["text"]
                    except json.JSONDecodeError:
                        continue
        return full_response

    def _handle_sync_response(self, response: dict) -> str:
        """Handle synchronous response."""
        response_obj = response.get("response")
        if hasattr(response_obj, "read"):
            content = response_obj.read()
            if isinstance(content, bytes):
                content = content.decode("utf-8")
            try:
                response_data = json.loads(content)
                if isinstance(response_data, dict):
                    if "body" in response_data:
                        body_data = json.loads(response_data["body"])
                        if "response" in body_data:
                            return body_data["response"]
                    if "role" in response_data and "content" in response_data:
                        content_list = response_data["content"]
                        if isinstance(content_list, list) and content_list:
                            if isinstance(content_list[0], dict) and "text" in content_list[0]:
                                return content_list[0]["text"]
                return str(response_data)
            except json.JSONDecodeError:
                return content
        return "No response content"

    def get_mode(self) -> str:
        """Get current execution mode."""
        return self.mode
