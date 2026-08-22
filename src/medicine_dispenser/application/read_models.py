"""Technology-independent read models returned by application queries."""

from dataclasses import dataclass
from datetime import date, datetime, time


@dataclass(frozen=True, slots=True)
class HealthView:
    """Lightweight backend-health read model."""

    status: str


@dataclass(frozen=True, slots=True)
class DeviceView:
    """Current persisted device/application state."""

    installed_compartments: int
    carrier_positions: int
    maximum_operational_compartments: int
    position_at_slot_l: int
    position_at_station_a: int


@dataclass(frozen=True, slots=True)
class CarouselPositionView:
    """One rotating carrier position and the fixed station currently aligned to it."""

    position: int
    position_code: str
    station: str
    compartment_id: str | None


@dataclass(frozen=True, slots=True)
class CarouselView:
    """Complete 12-position view of the current carousel state."""

    position_at_slot_l: int
    position_at_station_a: int
    installed_count: int
    maximum_operational_compartments: int
    positions: tuple[CarouselPositionView, ...]


@dataclass(frozen=True, slots=True)
class CompartmentMedicationView:
    """Expected medication content loaded into a compartment."""

    medication_id: int
    quantity: int


@dataclass(frozen=True, slots=True)
class CompartmentView:
    """Compartment state enriched with current placement and expected contents."""

    compartment_id: str
    lifecycle: str
    active: bool
    carrier_position: int | None
    contents: tuple[CompartmentMedicationView, ...]


@dataclass(frozen=True, slots=True)
class PatientView:
    """Patient data exposed by application queries."""

    patient_id: int
    display_name: str
    timezone: str
    active: bool


@dataclass(frozen=True, slots=True)
class MedicationView:
    """Medication catalog data exposed by application queries."""

    medication_id: int
    name: str
    strength: str | None
    description: str | None
    active: bool


@dataclass(frozen=True, slots=True)
class ScheduleView:
    """Medication schedule data exposed by application queries."""

    schedule_id: int
    patient_id: int
    medication_id: int
    quantity: int
    time_of_day: time
    recurrence_rule: str
    start_date: date
    timezone: str
    end_date: date | None
    active: bool


@dataclass(frozen=True, slots=True)
class ScheduledDoseView:
    """Concrete scheduled-dose occurrence exposed by application queries."""

    scheduled_dose_id: int
    schedule_id: int
    due_at: datetime
    state: str


@dataclass(frozen=True, slots=True)
class NextDoseView:
    """Next non-terminal dose and the catalog data needed to present it."""

    dose: ScheduledDoseView
    schedule: ScheduleView
    medication: MedicationView
    compartment_id: str | None


@dataclass(frozen=True, slots=True)
class AlertView:
    """Alert data exposed by application queries."""

    alert_id: int
    alert_type: str
    severity: str
    message: str
    created_at: datetime
    state: str


type AlertList = tuple[AlertView, ...]
