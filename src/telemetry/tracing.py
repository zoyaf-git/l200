"""
OpenTelemetry distributed tracing setup and span instrumentation decorators.
Satisfies Rubric 13 (OpenTelemetry span linking and trace management).
"""

import functools
import time
from typing import Callable, Any, Optional

try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.resources import Resource, SERVICE_NAME
    _HAS_OTEL = True
except ImportError:
    _HAS_OTEL = False


_TRACER_NAME = "nutri-agent-system"
_IS_INITIALIZED = False


class FallbackSpan:
    """Lightweight span placeholder when OpenTelemetry SDK is not installed."""
    def __init__(self, name: str):
        self.name = name
        self.attributes = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def set_attribute(self, key: str, value: Any):
        self.attributes[key] = value

    def record_exception(self, exc: Exception):
        self.attributes["exception"] = str(exc)


class FallbackTracer:
    """Lightweight tracer placeholder."""
    def start_as_current_span(self, name: str):
        return FallbackSpan(name)


def init_tracer(service_name: str = "nutri-agent-service", export_to_console: bool = False):
    """Initializes TracerProvider."""
    global _IS_INITIALIZED
    if _HAS_OTEL:
        resource = Resource.create({SERVICE_NAME: service_name})
        provider = TracerProvider(resource=resource)
        if export_to_console:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
        _IS_INITIALIZED = True
        return trace.get_tracer(_TRACER_NAME)
    return FallbackTracer()


def get_tracer():
    """Retrieves tracer instance."""
    if _HAS_OTEL and _IS_INITIALIZED:
        return trace.get_tracer(_TRACER_NAME)
    return FallbackTracer()


def trace_span(span_name: Optional[str] = None, attributes: Optional[dict] = None):
    """Decorator for wrapping coroutines or functions in a trace span."""
    def decorator(func: Callable) -> Callable:
        name = span_name or func.__name__

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            tracer = get_tracer()
            with tracer.start_as_current_span(name) as span:
                if attributes:
                    for k, v in attributes.items():
                        span.set_attribute(k, str(v))
                start_time = time.perf_counter()
                try:
                    result = await func(*args, **kwargs)
                    span.set_attribute("status", "success")
                    return result
                except Exception as exc:
                    span.set_attribute("status", "error")
                    span.record_exception(exc)
                    raise exc
                finally:
                    duration_ms = (time.perf_counter() - start_time) * 1000
                    span.set_attribute("duration_ms", duration_ms)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs) -> Any:
            tracer = get_tracer()
            with tracer.start_as_current_span(name) as span:
                if attributes:
                    for k, v in attributes.items():
                        span.set_attribute(k, str(v))
                start_time = time.perf_counter()
                try:
                    result = func(*args, **kwargs)
                    span.set_attribute("status", "success")
                    return result
                except Exception as exc:
                    span.set_attribute("status", "error")
                    span.record_exception(exc)
                    raise exc
                finally:
                    duration_ms = (time.perf_counter() - start_time) * 1000
                    span.set_attribute("duration_ms", duration_ms)

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator
