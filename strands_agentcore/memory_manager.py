"""
AgentCore Memory Manager for Healthcare AI Agents.

Provides short-term memory (multi-turn conversation context) and
long-term memory (cross-session patient interaction history) using
Amazon Bedrock AgentCore Memory service.

STM: Maintains conversation history within a session so agents have
     context for follow-up questions (e.g., "what about the cost?" after
     a billing query).

LTM: Extracts and stores facts across sessions using SemanticMemoryStrategy
     (e.g., "user previously asked about COPD supplies", "patient is 65-year-old
     male with diabetes").

Cost: STM is included with AgentCore Runtime at no extra charge.
      LTM incurs $0.75/1,000 records stored + $0.50/1,000 retrieval calls.
"""

import os
import logging
from typing import Optional

from bedrock_agentcore.memory.integrations.strands.config import (
    AgentCoreMemoryConfig,
    RetrievalConfig,
)
from bedrock_agentcore.memory.integrations.strands.session_manager import (
    AgentCoreMemorySessionManager,
)

logger = logging.getLogger(__name__)


def create_memory_session_manager(
    actor_id: str,
    session_id: str,
    memory_id: Optional[str] = None,
    use_long_term_memory: bool = False,
) -> AgentCoreMemorySessionManager:
    """Create an AgentCore memory session manager for healthcare agents.

    Configures both short-term (conversation history) and optionally long-term
    (semantic fact extraction) memory for the healthcare multi-agent system.

    Args:
        actor_id: Unique identifier for the user/clinician (e.g., Cognito sub claim).
        session_id: Unique identifier for the current conversation session.
        memory_id: AgentCore Memory resource ID. Falls back to MEMORY_ID env var.
        use_long_term_memory: Whether to enable LTM fact retrieval. Defaults to
            USE_LONG_TERM_MEMORY env var or False.

    Returns:
        AgentCoreMemorySessionManager bound to the user and session.

    Raises:
        ValueError: If no memory_id is provided or found in environment.
    """
    if memory_id is None:
        memory_id = os.environ.get("MEMORY_ID")

    if not memory_id:
        raise ValueError(
            "Memory ID is required. Set MEMORY_ID environment variable "
            "or pass memory_id parameter."
        )

    # Check environment override for LTM
    env_ltm = os.environ.get("USE_LONG_TERM_MEMORY", "false").lower()
    use_ltm = use_long_term_memory or env_ltm == "true"

    region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")

    # Configure LTM retrieval if enabled
    # Healthcare-specific: retrieve patient interaction facts to maintain
    # continuity across clinical sessions
    retrieval_config = None
    if use_ltm:
        top_k = int(os.environ.get("LTM_TOP_K", "10"))
        relevance_score = float(os.environ.get("LTM_RELEVANCE_SCORE", "0.3"))

        retrieval_config = {
            "/facts/{actorId}": RetrievalConfig(
                top_k=top_k,
                relevance_score=relevance_score,
            )
        }
        logger.info(
            f"LTM enabled: top_k={top_k}, relevance_score={relevance_score}"
        )

    config = AgentCoreMemoryConfig(
        memory_id=memory_id,
        session_id=session_id,
        actor_id=actor_id,
        retrieval_config=retrieval_config,
    )

    session_manager = AgentCoreMemorySessionManager(
        agentcore_memory_config=config,
        region_name=region,
    )

    logger.info(
        f"Memory session created: actor={actor_id}, session={session_id}, "
        f"ltm={'enabled' if use_ltm else 'disabled'}"
    )
    return session_manager
