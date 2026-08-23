"""
Telemetry and Security Scrubbing package.
Provides structured logging, OpenTelemetry distributed tracing, and PII/PHI redaction.
"""

from .logging import configure_logging, get_logger
from .tracing import init_tracer, get_tracer, trace_span
from .scrubbing import scrub_sensitive_data

__all__ = [
    "configure_logging",
    "get_logger",
    "init_tracer",
    "get_tracer",
    "trace_span",
    "scrub_sensitive_data",
]
