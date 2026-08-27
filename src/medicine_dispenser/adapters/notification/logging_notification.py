"""Logging notification adapter used until an external delivery provider is selected."""

import logging

logger = logging.getLogger(__name__)


class LoggingNotificationAdapter:
    def notify(
        self,
        *,
        notification_type: str,
        title: str,
        message: str,
        severity: str,
        metadata: dict[str, str] | None = None,
    ) -> None:
        logger.log(
            (
                logging.WARNING
                if severity.upper() in {"WARNING", "ERROR", "CRITICAL"}
                else logging.INFO
            ),
            "notification type=%s title=%s message=%s metadata=%s",
            notification_type,
            title,
            message,
            metadata or {},
        )
