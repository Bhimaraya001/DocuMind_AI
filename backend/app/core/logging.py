"""Logging configuration and sensitive data sanitization for DocuMind AI."""

import logging
import re
import sys

# Regex pattern to match URI credentials or API keys in logs
SENSITIVE_PATTERNS = [
    re.compile(r"(mongodb(?:\+srv)?://)([^:@\s]+):([^@\s]+)@", re.IGNORECASE),
    re.compile(r"(AIzaSy[0-9A-Za-z-_]{33})", re.IGNORECASE),
    re.compile(r"(api[_-]?key\s*[:=]\s*['\"]?)([^'\"\s]+)(['\"]?)", re.IGNORECASE),
]


class SanitizingFormatter(logging.Formatter):
    """Custom logging formatter that strips API keys and credentials from log messages."""

    def format(self, record: logging.LogRecord) -> str:
        original = super().format(record)
        sanitized = original

        # Mask Mongo credentials: mongodb://user:pass@host -> mongodb://***:***@host
        sanitized = SENSITIVE_PATTERNS[0].sub(r"\1***:***@", sanitized)
        # Mask Google API keys
        sanitized = SENSITIVE_PATTERNS[1].sub(r"AIzaSy***", sanitized)
        # Mask generic API key statements
        sanitized = SENSITIVE_PATTERNS[2].sub(r"\1***\3", sanitized)

        return sanitized


def setup_logging(debug: bool = False) -> logging.Logger:
    """Configure root logger with structured formatting and safety sanitization."""
    log_level = logging.DEBUG if debug else logging.INFO

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(log_level)

    formatter = SanitizingFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Avoid duplicate handlers on re-initialization
    if not root_logger.handlers:
        root_logger.addHandler(handler)
    else:
        root_logger.handlers = [handler]

    # Suppress verbose noisy third-party libraries in debug mode
    logging.getLogger("pymongo").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("watchfiles").setLevel(logging.WARNING)

    return logging.getLogger("documind")
