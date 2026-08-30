"""Pure domain models for the Medicine Dispenser product."""

from medicine_dispenser.domain.models.actor import SYSTEM_ACTOR, ActorContext
from medicine_dispenser.domain.models.carousel import (
    ALL_CARRIER_SLOTS,
    CARRIER_SLOT_COUNT,
    MAX_OPERATIONAL_CONTAINERS,
    CarouselPose,
    CarrierSlot,
)
from medicine_dispenser.domain.models.confirmation import PreGateDispenseConfirmation
from medicine_dispenser.domain.models.container import Container
from medicine_dispenser.domain.models.container_placement import (
    ContainerPlacement,
    validate_container_placements,
)
from medicine_dispenser.domain.models.device_dispense_event import DeviceDispenseEvent, DispenseItem
from medicine_dispenser.domain.models.events import (
    Alert,
    InspectionEvent,
    PickupEvent,
    PresentationEvent,
    SystemEvent,
)
from medicine_dispenser.domain.models.grouping import DispenseGroupingDecision
from medicine_dispenser.domain.models.medication import ContainerMedication, Medication
from medicine_dispenser.domain.models.patient import Patient
from medicine_dispenser.domain.models.preparation_plan import (
    ContainerPreparationItem,
    ContainerPreparationPlan,
)
from medicine_dispenser.domain.models.prescription import Prescription
from medicine_dispenser.domain.models.schedule import Schedule
from medicine_dispenser.domain.models.scheduled_dose import DoseAssignment, ScheduledDose

# Historical M0-M6 aliases. New production code must use canonical terminology.
CarrierPosition = CarrierSlot
ALL_CARRIER_POSITIONS = ALL_CARRIER_SLOTS
CARRIER_POSITION_COUNT = CARRIER_SLOT_COUNT
MAX_OPERATIONAL_COMPARTMENTS = MAX_OPERATIONAL_CONTAINERS
RemovableCompartment = Container
CompartmentPlacement = ContainerPlacement
CompartmentMedication = ContainerMedication
validate_placements = validate_container_placements

__all__ = [
    "ALL_CARRIER_SLOTS",
    "CARRIER_SLOT_COUNT",
    "MAX_OPERATIONAL_CONTAINERS",
    "ActorContext",
    "SYSTEM_ACTOR",
    "Alert",
    "CarouselPose",
    "CarrierSlot",
    "Container",
    "ContainerMedication",
    "ContainerPlacement",
    "ContainerPreparationItem",
    "ContainerPreparationPlan",
    "DeviceDispenseEvent",
    "DispenseGroupingDecision",
    "DispenseItem",
    "DoseAssignment",
    "InspectionEvent",
    "Medication",
    "Patient",
    "PickupEvent",
    "PreGateDispenseConfirmation",
    "PresentationEvent",
    "Prescription",
    "Schedule",
    "ScheduledDose",
    "SystemEvent",
    "validate_container_placements",
    # Historical compatibility exports.
    "ALL_CARRIER_POSITIONS",
    "CARRIER_POSITION_COUNT",
    "CarrierPosition",
    "CompartmentMedication",
    "CompartmentPlacement",
    "MAX_OPERATIONAL_COMPARTMENTS",
    "RemovableCompartment",
    "validate_placements",
]
