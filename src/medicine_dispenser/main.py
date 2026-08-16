"""Application entry point for the Medicine Dispenser production package."""

import logging

from medicine_dispenser.config.logging_config import configure_logging
from medicine_dispenser.config.settings import Settings

logger = logging.getLogger(__name__)


def create_settings() -> Settings:
    """Create validated runtime settings."""

    return Settings()


def main() -> None:
    """Start the Milestone 0 application shell."""

    settings = create_settings()
    configure_logging(settings.log_level)

    logger.info("%s starting", settings.app_name)
    logger.info("Environment: %s", settings.environment)
    logger.info("Simulation mode: %s", settings.simulation_mode)


if __name__ == "__main__":
    main()
