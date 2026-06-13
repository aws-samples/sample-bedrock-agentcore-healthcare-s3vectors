"""
Strands @tool wrapper for AgentCore Code Interpreter.

Exposes execute_billing_calculation as a tool the Medical Billing Agent
can call to perform precise arithmetic, build cost tables, and run
projections that an LLM should not do via token prediction alone.
"""

import os
import logging
from strands import tool

from tools.code_interpreter import HealthcareCodeInterpreter

logger = logging.getLogger(__name__)

# Module-level singleton — reused across tool calls within a session
_code_interpreter = None


def _get_code_interpreter() -> HealthcareCodeInterpreter:
    """Get or create the Code Interpreter instance."""
    global _code_interpreter
    if _code_interpreter is None:
        region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
        _code_interpreter = HealthcareCodeInterpreter(region)
    return _code_interpreter


@tool
def execute_billing_calculation(code: str) -> str:
    """Execute Python code for medical billing calculations in a secure sandbox.

    Use this tool when you need to perform precise arithmetic or data analysis:
    - Calculate monthly/annual supply costs with quantity limits
    - Compare costs across multiple CPT codes
    - Project costs with inflation adjustments
    - Aggregate billing items for a treatment plan
    - Generate cost breakdowns and summaries

    The sandbox has pandas, numpy, and standard Python libraries available.
    State persists between calls within the same agent session.

    Args:
        code: Python code to execute. Must print() results for the agent to see them.
              Example: print(f"Monthly cost: ${0.41 * 100:.2f}")

    Returns:
        Execution output as a JSON string with results.
    """
    logger.info("Executing billing calculation in Code Interpreter")
    return _get_code_interpreter().execute_python(code)
