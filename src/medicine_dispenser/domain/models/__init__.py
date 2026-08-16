"""Pure domain models for the Medicine Dispenser product."""

from medicine_dispenser.domain.models.carousel import (
    ALL_CARRIER_POSITIONS,
    CARRIER_POSITION_COUNT,
    MAX_OPERATIONAL_COMPARTMENTS,
    CarouselPose,
    CarrierPosition,
)
from medicine_dispenser.domain.models.compartment import RemovableCompartment
from medicine_dispenser.domain.models.events import (
    Alert,
    InspectionEvent,
    PickupEvent,
    PresentationEvent,
    SystemEvent,
)
from medicine_dispenser.domain.models.medication import CompartmentMedication, Medication
from medicine_dispenser.domain.models.patient import Patient
from medicine_dispenser.domain.models.placement import CompartmentPlacement, validate_placements
from medicine_dispenser.domain.models.schedule import Schedule
from medicine_dispenser.domain.models.scheduled_dose import DoseAssignment, ScheduledDose

__all__ = [
    "ALL_CARRIER_POSITIONS",
    "CARRIER_POSITION_COUNT",
    "MAX_OPERATIONAL_COMPARTMENTS",
    "Alert",
    "CarouselPose",
    "CarrierPosition",
    "CompartmentMedication",
    "CompartmentPlacement",
    "DoseAssignment",
    "InspectionEvent",
    "Medication",
    "Patient",
    "PickupEvent",
    "PresentationEvent",
    "RemovableCompartment",
    "Schedule",
    "ScheduledDose",
    "SystemEvent",
    "validate_placements",
]
