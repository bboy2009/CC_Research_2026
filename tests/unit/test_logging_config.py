"""Tests for logging configuration."""

import logging

import pytest

from medicine_dispenser.config.logging_config import configure_logging


def test_configure_logging_sets_root_level() -> None:
    configure_logging("WARNING")

    assert logging.getLogger().level == logging.WARNING


def test_configure_logging_rejects_invalid_level() -> None:
    with pytest.raises(ValueError, match="Unsupported log level"):
        configure_logging("INVALID")
