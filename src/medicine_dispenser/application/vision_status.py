"""Read-only M5 vision configuration/status for diagnostics and UI integration."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VisionStatusView:
    mode: str
    provider: str | None
    model: str | None
    calibrated_medications: int
    minimum_confidence: float | None
    gating_enabled: bool
    identity_mode: str
    note: str


class VisionStatusService:
    def __init__(self, view: VisionStatusView) -> None:
        self._view = view

    def status(self) -> VisionStatusView:
        return self._view
