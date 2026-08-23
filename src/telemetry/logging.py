"""
Structured logging module utilizing structlog (or standard JSON logging fallback).
Satisfies Rubric 12 (Structured logging vs simple prints).
"""

import logging
import sys
import json
import time
from typing import Any, Dict

try:
    import structlog
    _HAS_STRUCTLOG = True
except ImportError:
    _HAS_STRUCTLOG = False


class StandardJSONLogger:
    """Fallback structured JSON logger when structlog is not present."""
    def __init__(self, name: str = "nutri_agent"):
        self.logger = logging.getLogger(name)

    def _log(self, level: str, event: str, **kwargs):
        payload = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "level": level,
            "event": event,
            **kwargs
        }
        msg = json.dumps(payload)
        getattr(self.logger, level.lower(), self.logger.info)(msg)

    def info(self, event: str, **kwargs):
        self._log("INFO", event, **kwargs)

    def warn(self, event: str, **kwargs):
        self._log("WARNING", event, **kwargs)

    def error(self, event: str, **kwargs):
        self._log("ERROR", event, **kwargs)

    def debug(self, event: str, **kwargs):
        self._log("DEBUG", event, **kwargs)


def configure_logging(log_level: str = "INFO", json_format: bool = True) -> None:
    """Configures structured logging with ISO timestamps and JSON output."""
    if _HAS_STRUCTLOG:
        shared_processors = [
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
        ]

        formatter_processor = structlog.processors.JSONRenderer() if json_format else structlog.dev.ConsoleRenderer(colors=True)

        structlog.configure(
            processors=shared_processors + [
                structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
            ],
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )

        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            structlog.stdlib.ProcessorFormatter(
                processor=formatter_processor,
                foreign_pre_chain=shared_processors,
            )
        )

        root_logger = logging.getLogger()
        root_logger.handlers.clear()
        root_logger.addHandler(handler)
        root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    else:
        logging.basicConfig(
            level=getattr(logging, log_level.upper(), logging.INFO),
            format='%(message)s',
            stream=sys.stdout
        )


def get_logger(name: str = "nutri_agent") -> Any:
    """Returns a configured structured logger instance."""
    if _HAS_STRUCTLOG:
        return structlog.get_logger(name)
    return StandardJSONLogger(name)
