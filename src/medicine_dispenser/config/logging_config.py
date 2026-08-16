"""Logging configuration for the Medicine Dispenser application."""

import logging
from typing import Final

_LOG_LEVELS: Final[dict[str, int]] = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


def configure_logging(level: str) -> None:
    """Configure process-wide standard-library logging."""

    normalized_level = level.upper()
    numeric_level = _LOG_LEVELS.get(normalized_level)

    if numeric_level is None:
        raise ValueError(f"Unsupported log level: {level}")

    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        force=True,
    )
