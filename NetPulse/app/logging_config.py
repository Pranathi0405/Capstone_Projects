import logging
import re
from functools import lru_cache

import structlog


SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
SENSITIVE_FIELDS = frozenset({"password", "token", "api_key", "authorization", "secret"})


def safe_device_id(device_id: str) -> str:
    return device_id if SAFE_ID.fullmatch(device_id) else "[invalid device ID]"


def redact_sensitive_fields(_logger, _method_name, event: dict) -> dict:
    for key in event.keys():
        if key.lower() in SENSITIVE_FIELDS:
            event[key] = "***"
    return event


@lru_cache(maxsize=1)
def configure_logging() -> None:
    logger = logging.getLogger("app")
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler())
    logger.propagate = False
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            redact_sensitive_fields,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )
