"""
AgentCore Code Interpreter integration for Healthcare AI Agents.

Provides a secure, sandboxed Python execution environment for agents
to perform computations that require precision:
- Medical billing cost calculations (monthly/annual projections)
- Drug dosage computations
- Insurance coverage comparisons
- Statistical analysis on patient cohorts
- Supply cost aggregation with inflation adjustments

Uses Amazon Bedrock AgentCore Code Interpreter which runs code in
an isolated microVM sandbox with no network access to external systems.

Cost: Billed per session-second of execution time.
"""

import json
import logging
import os

logger = logging.getLogger(__name__)


class HealthcareCodeInterpreter:
    """Code Interpreter wrapper for healthcare billing computations.

    Manages a persistent session so state (variables, dataframes) is
    retained across multiple code executions within a single agent turn.
    """

    def __init__(self, region: str = None):
        """Initialize Code Interpreter.

        Args:
            region: AWS region. Defaults to AWS_DEFAULT_REGION env var.
        """
        self.region = region or os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
        self._client = None

    def _get_client(self):
        """Lazy-initialize the Code Interpreter client."""
        if self._client is None:
            from bedrock_agentcore.tools.code_interpreter_client import CodeInterpreter

            self._client = CodeInterpreter(self.region)
            self._client.start()
            logger.info(f"Code Interpreter session started in {self.region}")
        return self._client

    def execute_python(self, code: str) -> str:
        """Execute Python code in the AgentCore sandbox.

        The sandbox has common libraries pre-installed (numpy, pandas,
        matplotlib, etc.) but no network access.

        Args:
            code: Python code to execute.

        Returns:
            JSON string with execution results or error details.
        """
        client = self._get_client()
        try:
            response = client.invoke(
                "executeCode",
                {"code": code, "language": "python", "clearContext": False},
            )

            # Consume the event stream
            results = []
            stream = response.get("stream")
            if stream:
                for event in stream:
                    if "result" in event:
                        result = event["result"]
                        # Extract structured content (stdout, stderr, exitCode)
                        structured = result.get("structuredContent", {})
                        content = result.get("content", [])

                        output = {
                            "stdout": structured.get("stdout", ""),
                            "stderr": structured.get("stderr", ""),
                            "exitCode": structured.get("exitCode"),
                            "executionTime": structured.get("executionTime"),
                            "isError": result.get("isError", False),
                        }

                        # Also include text content if present
                        for item in content:
                            if item.get("type") == "text":
                                output["text"] = item.get("text", "")

                        results.append(output)

            if results:
                return json.dumps(results, indent=2)
            return json.dumps({"status": "executed", "output": "No return value"})

        except Exception as e:
            logger.error(f"Code execution failed: {e}")
            return json.dumps({"error": f"Code execution failed: {str(e)}"})

    def cleanup(self):
        """Stop the Code Interpreter session.

        AgentCore auto-cleans inactive sessions, but explicit cleanup
        releases resources immediately.
        """
        if self._client:
            try:
                self._client.stop()
            except Exception as e:
                logger.warning(f"Cleanup warning: {e}")
            self._client = None
            logger.info("Code Interpreter session stopped")
