"""Root-level agent client for CLI and testing usage.

Re-exports the full HealthcareAgentClient from streamlit_app for backward
compatibility with existing scripts.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "streamlit_app"))

from agent_client import HealthcareAgentClient, CognitoAuthenticator, AuthenticationError

__all__ = ["HealthcareAgentClient", "CognitoAuthenticator", "AuthenticationError"]
