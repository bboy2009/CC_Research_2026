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

    installed_containers: int
    carrier_slots: int
    maximum_operational_containers: int
    slot_at_position_l: int
    slot_at_position_a: int


@dataclass(frozen=True, slots=True)
class CarouselSlotView:
    """One rotating carrier position and the fixed Base Position currently aligned to it."""

    slot: int
    slot_code: str
    base_position: str
    container_id: str | None

    @property
    def position(self) -> int:
        return self.slot

    @property
    def position_code(self) -> str:
        return self.slot_code

    @property
    def station(self) -> str:
        return self.base_position

    @property
    def compartment_id(self) -> str | None:
        return self.container_id


@dataclass(frozen=True, slots=True)
class CarouselView:
    """Complete 12-position view of the current carousel state."""

    slot_at_position_l: int
    slot_at_position_a: int
    installed_count: int
    maximum_operational_containers: int
    installable_headroom: int
    slots: tuple[CarouselSlotView, ...]

    @property
    def positions(self) -> tuple[CarouselSlotView, ...]:
        return self.slots

    @property
    def position_at_slot_l(self) -> int:
        return self.slot_at_position_l

    @property
    def position_at_station_a(self) -> int:
        return self.slot_at_position_a

    @property
    def maximum_operational_compartments(self) -> int:
        return self.maximum_operational_containers


@dataclass(frozen=True, slots=True)
class ContainerMedicationView:
    """Expected medication content loaded into a Container."""

    medication_id: int
    quantity: int


@dataclass(frozen=True, slots=True)
class ContainerView:
    """Container state enriched with current placement, validity and assignment."""

    container_id: str
    lifecycle: str
    active: bool
    carrier_slot: int | None
    contents: tuple[ContainerMedicationView, ...]
    content_validity: str = "UNKNOWN"
    assignment_state: str = "UNASSIGNED"
    placement_trust: str = "UNTRUSTED"
    storage_outcome: str | None = None
    storage_reason: str | None = None
    recovery_needed: bool = False
    recovery_reason: str | None = None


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
    form: str | None = None
    manufacturer: str | None = None
    strength_value: int | None = None
    strength_unit: str | None = None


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
    prescription_id: int | None = None
    frequency: str | None = None
    meal_relationship: str | None = None
    instructions: str | None = None
    duration_type: str | None = None
    course_quantity: int | None = None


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
    container_id: str | None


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


@dataclass(frozen=True, slots=True)
class DispenseGroupingDecisionView:
    grouping_decision_id: int
    patient_id: int
    schedule_ids: tuple[int, ...]
    grouping_key: str
    mode: str
    effective_from: date
    active: bool


@dataclass(frozen=True, slots=True)
class PrescriptionView:
    prescription_id: int
    patient_id: int
    medication_id: int
    dose_quantity: int
    frequency: str
    instructions: str | None
    start_date: date
    timezone: str
    end_date: date | None
    safety_policy: str | None
    active: bool
    meal_relationship: str = "NONE"
    duration_type: str = "LIFETIME"
    course_quantity: int | None = None
