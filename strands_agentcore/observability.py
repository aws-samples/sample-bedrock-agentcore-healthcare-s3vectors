"""
OpenTelemetry instrumentation for Healthcare AI Agents.

Provides OTEL-compatible tracing for AgentCore Observability integration.
Traces agent tool calls, memory operations, and supervisor routing decisions
so they appear in CloudWatch Traces when deployed to AgentCore Runtime.

AgentCore Observability automatically collects:
- Session-level metrics (latency, token usage)
- Span-level traces per tool invocation
- Custom attributes (user role, agent name, query type)

This module adds application-level spans that complement the automatic
instrumentation, giving deeper visibility into healthcare-specific operations.

Setup:
- When running in AgentCore Runtime: OTEL is auto-configured by the platform
- When running locally: Set OTEL_EXPORTER_OTLP_ENDPOINT for a local collector
  or leave unset for no-op tracing (zero overhead in local dev)
"""

import os
import logging
from contextlib import contextmanager
from typing import Optional

from opentelemetry import trace
from opentelemetry.trace import StatusCode
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource

logger = logging.getLogger(__name__)

# Module-level tracer
_tracer = None
_initialized = False


def initialize_tracing(
    service_name: str = "healthcare-ai-agents",
    export_to_console: bool = False,
) -> None:
    """Initialize OpenTelemetry tracing.

    In AgentCore Runtime, OTEL is auto-configured — this adds the app-level
    TracerProvider. Locally, this enables console export for debugging.

    Args:
        service_name: OTEL service name for resource identification.
        export_to_console: If True, exports spans to stdout (for local debugging).
    """
    global _initialized

    if _initialized:
        return

    resource = Resource.create({
        "service.name": service_name,
        "service.version": "1.0.0",
        "deployment.environment": os.environ.get("ENVIRONMENT", "development"),
    })

    provider = TracerProvider(resource=resource)

    # In AgentCore Runtime, the OTLP exporter is auto-configured.
    # Locally, optionally export to console for debugging.
    if export_to_console or os.environ.get("OTEL_TRACE_CONSOLE", "").lower() == "true":
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    # Check if OTLP endpoint is configured (local collector or AgentCore)
    otlp_endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")
    if otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

            otlp_exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
            provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
            logger.info(f"OTLP trace export configured: {otlp_endpoint}")
        except ImportError:
            logger.warning("OTLP exporter not available. Install opentelemetry-exporter-otlp.")

    trace.set_tracer_provider(provider)
    _initialized = True
    logger.info(f"Tracing initialized: service={service_name}")


def get_tracer(name: str = "healthcare-ai-agents") -> trace.Tracer:
    """Get or create an OTEL tracer.

    Initializes tracing on first call if not already done.
    """
    global _tracer
    if _tracer is None:
        initialize_tracing()
        _tracer = trace.get_tracer(name)
    return _tracer


@contextmanager
def trace_agent_call(
    agent_name: str,
    query: str,
    actor_id: Optional[str] = None,
    session_id: Optional[str] = None,
):
    """Context manager to trace a complete agent invocation.

    Creates a span covering the full agent call lifecycle, recording
    the query, agent name, user context, and outcome.

    Usage:
        with trace_agent_call("billing_agent", query, actor_id=user_id):
            result = billing_agent(query)

    Args:
        agent_name: Name of the agent being invoked.
        query: The user query being processed.
        actor_id: Authenticated user ID (for correlation).
        session_id: Conversation session ID.
    """
    tracer = get_tracer()

    with tracer.start_as_current_span(
        name=f"agent.{agent_name}",
        attributes={
            "agent.name": agent_name,
            "agent.query": query[:500],  # Truncate long queries
            "agent.query_length": len(query),
            "user.id": actor_id or "anonymous",
            "session.id": session_id or "unknown",
        },
    ) as span:
        try:
            yield span
            span.set_status(StatusCode.OK)
        except Exception as e:
            span.set_status(StatusCode.ERROR, str(e))
            span.record_exception(e)
            raise


@contextmanager
def trace_tool_call(tool_name: str, **attributes):
    """Context manager to trace a tool invocation within an agent.

    Creates a child span for individual tool calls (vector search,
    code interpreter, memory operations).

    Usage:
        with trace_tool_call("query_medical_billing", cpt_code="A4216"):
            result = s3_vectors_client.query_vectors(...)

    Args:
        tool_name: Name of the tool being called.
        **attributes: Additional span attributes (e.g., cpt_code, patient_id).
    """
    tracer = get_tracer()

    span_attributes = {"tool.name": tool_name}
    for key, value in attributes.items():
        span_attributes[f"tool.{key}"] = str(value)

    with tracer.start_as_current_span(
        name=f"tool.{tool_name}",
        attributes=span_attributes,
    ) as span:
        try:
            yield span
            span.set_status(StatusCode.OK)
        except Exception as e:
            span.set_status(StatusCode.ERROR, str(e))
            span.record_exception(e)
            raise


@contextmanager
def trace_memory_operation(operation: str, actor_id: str, session_id: str):
    """Trace memory read/write operations.

    Args:
        operation: One of 'create_event', 'list_events', 'retrieve_records'.
        actor_id: User identifier.
        session_id: Session identifier.
    """
    tracer = get_tracer()

    with tracer.start_as_current_span(
        name=f"memory.{operation}",
        attributes={
            "memory.operation": operation,
            "memory.actor_id": actor_id,
            "memory.session_id": session_id,
        },
    ) as span:
        try:
            yield span
            span.set_status(StatusCode.OK)
        except Exception as e:
            span.set_status(StatusCode.ERROR, str(e))
            span.record_exception(e)
            raise
