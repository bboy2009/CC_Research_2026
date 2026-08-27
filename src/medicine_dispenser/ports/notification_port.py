"""Outbound notification boundary for user-attention events."""

from typing import Protocol


class NotificationPort(Protocol):
    def notify(
        self,
        *,
        notification_type: str,
        title: str,
        message: str,
        severity: str,
        metadata: dict[str, str] | None = None,
    ) -> None: ...
