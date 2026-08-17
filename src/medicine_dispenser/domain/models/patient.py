"""Patient domain model."""

from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import require_non_empty, require_positive


@dataclass(frozen=True, slots=True)
class Patient:
    """Patient identity and local scheduling timezone."""

    patient_id: int
    display_name: str
    timezone: str
    active: bool = True

    def __post_init__(self) -> None:
        require_positive(self.patient_id, "patient_id")
        object.__setattr__(
            self,
            "display_name",
            require_non_empty(self.display_name, "display_name"),
        )
        timezone = require_non_empty(self.timezone, "timezone")
        try:
            ZoneInfo(timezone)
        except ZoneInfoNotFoundError as error:
            raise DomainValidationError(f"Unknown timezone: {timezone}") from error
        object.__setattr__(self, "timezone", timezone)
