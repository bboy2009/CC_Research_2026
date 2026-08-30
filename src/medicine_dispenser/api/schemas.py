"""Pydantic request/response contracts for the production API."""

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    """Shared API-model configuration."""

    model_config = ConfigDict(extra="forbid")


class HealthResponse(ApiModel):
    status: str


class DeviceResponse(ApiModel):
    simulation_mode: bool
    installed_containers: int
    carrier_slots: int
    maximum_operational_containers: int
    slot_at_position_l: int
    slot_at_position_a: int
    state: str | None = None
    position_l_state: str | None = None
    position_l_container_id: str | None = None
    lights_on: bool | None = None
    active_fault: str | None = None
    homed: bool | None = None
    last_action: str | None = None


class VisionStatusResponse(ApiModel):
    mode: str
    provider: str | None
    primary_model: str | None
    fallback_model: str | None
    fallback_confidence_threshold: float | None
    calibrated_medications: int
    minimum_confidence: float | None
    gating_enabled: bool
    identity_mode: str
    note: str


class CarouselSlotResponse(ApiModel):
    slot: int
    slot_code: str
    base_position: str
    container_id: str | None


class CarouselResponse(ApiModel):
    slot_at_position_l: int
    slot_at_position_a: int
    installed_count: int
    maximum_operational_containers: int
    installable_headroom: int
    slots: list[CarouselSlotResponse]


class ContainerMedicationResponse(ApiModel):
    medication_id: int
    quantity: int


class ContainerResponse(ApiModel):
    container_id: str
    lifecycle: str
    active: bool
    carrier_slot: int | None
    contents: list[ContainerMedicationResponse]
    content_validity: str = "UNKNOWN"
    assignment_state: str = "UNASSIGNED"
    placement_trust: str = "UNTRUSTED"
    storage_outcome: str | None = None
    storage_reason: str | None = None
    recovery_needed: bool = False
    recovery_reason: str | None = None


class PatientCreateRequest(ApiModel):
    patient_id: int = Field(gt=0)
    display_name: str = Field(min_length=1)
    timezone: str = Field(min_length=1)
    active: bool = True


class PatientResponse(ApiModel):
    patient_id: int
    display_name: str
    timezone: str
    active: bool


class MedicationCreateRequest(ApiModel):
    medication_id: int = Field(gt=0)
    name: str = Field(min_length=1)
    strength: str | None = None
    description: str | None = None
    active: bool = True
    form: str | None = None
    manufacturer: str | None = None
    strength_value: int | None = Field(default=None, gt=0)
    strength_unit: str | None = Field(default=None, pattern="^(mg|mcg|g|IU)$")


class MedicationResponse(ApiModel):
    medication_id: int
    name: str
    strength: str | None
    description: str | None
    active: bool
    form: str | None = None
    manufacturer: str | None = None
    strength_value: int | None = None
    strength_unit: str | None = None


class ScheduleCreateRequest(ApiModel):
    schedule_id: int = Field(gt=0)
    patient_id: int = Field(gt=0)
    medication_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    time_of_day: time
    recurrence_rule: str = Field(min_length=1)
    start_date: date
    timezone: str = Field(min_length=1)
    end_date: date | None = None
    active: bool = True
    prescription_id: int | None = None


class ScheduleResponse(ApiModel):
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


class DispenseGroupingDecisionCreateRequest(ApiModel):
    grouping_decision_id: int = Field(gt=0)
    patient_id: int = Field(gt=0)
    schedule_ids: list[int] = Field(min_length=1)
    grouping_key: str = Field(min_length=1, max_length=80)
    mode: str = Field(pattern="^(TOGETHER|SEPARATE|together|separate)$")
    effective_from: date
    active: bool = True


class DispenseGroupingDecisionResponse(ApiModel):
    grouping_decision_id: int
    patient_id: int
    schedule_ids: list[int]
    grouping_key: str
    mode: str
    effective_from: date
    active: bool


class ScheduledDoseResponse(ApiModel):
    scheduled_dose_id: int
    schedule_id: int
    due_at: datetime
    state: str


class NextDoseResponse(ApiModel):
    dose: ScheduledDoseResponse
    schedule: ScheduleResponse
    medication: MedicationResponse
    container_id: str | None


class AlertResponse(ApiModel):
    alert_id: int
    alert_type: str
    severity: str
    message: str
    created_at: datetime
    state: str
    related_event_key: str | None = None
    impact: str | None = None
    reason: str | None = None
    device_action: str | None = None
    user_action: str | None = None
    recovery_target: str | None = None


class SimulatorStatusResponse(ApiModel):
    state: str
    slot_at_position_l: int
    slot_at_position_a: int
    position_l_slot: int
    position_l_state: str
    position_l_container_id: str | None
    lights_on: bool
    active_fault: str | None
    homed: bool
    last_action: str


class SimulatorMoveRequest(ApiModel):
    slot: int = Field(ge=1, le=12)
    base_position: str = Field(min_length=1, max_length=1)


class SimulatorLightRequest(ApiModel):
    on: bool


class SimulatorInsertRequest(ApiModel):
    container_id: str = Field(min_length=3)


class SimulatorFaultRequest(ApiModel):
    fault: str = Field(min_length=1)


class SimulatorHandoffRequest(ApiModel):
    state: str = Field(min_length=1)


class LoadContentRequest(BaseModel):
    medication_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class RefillStartRequest(BaseModel):
    container_id: str = Field(min_length=3, max_length=32)
    contents: list[LoadContentRequest] = Field(min_length=1)


class RequestedContentResponse(BaseModel):
    medication_id: int
    medication_name: str
    quantity: int


class LoadWorkflowResponse(BaseModel):
    phase: str
    container_id: str
    target_slot: int
    target_slot_code: str
    position_l_state: str
    requested_contents: list[RequestedContentResponse]
    identity_verification: str | None
    medication_verification: str | None
    completed_slot: int | None
    next_access_slot: int | None
    message: str


class RefillCandidateResponse(BaseModel):
    container_id: str
    lifecycle: str


class RefillOverviewResponse(BaseModel):
    needs_refill: list[RefillCandidateResponse]
    active: LoadWorkflowResponse | None


class DoseStatusItemResponse(ApiModel):
    scheduled_dose_id: int
    schedule_id: int
    due_at: datetime
    state: str
    container_id: str | None


class DoseEventStatusItemResponse(ApiModel):
    event_key: str
    scheduled_dose_ids: list[int]
    due_at: datetime
    state: str
    container_id: str | None


class DoseWorkflowOverviewResponse(ApiModel):
    now: datetime
    doses: list[DoseStatusItemResponse]
    events: list[DoseEventStatusItemResponse]


class DoseTickResponse(ApiModel):
    now: datetime
    created_dose_ids: list[int]
    resolved_pickup_ids: list[int]
    processed_dose_ids: list[int]


class ClockAdvanceRequest(ApiModel):
    minutes: int = Field(gt=0, le=10080)


class PrescriptionCreateRequest(ApiModel):
    patient_id: int = Field(gt=0)
    medication_id: int = Field(gt=0)
    dose_quantity: int = Field(gt=0)
    frequency: str = Field(min_length=1)
    instructions: str | None = None
    start_date: date
    timezone: str = Field(min_length=1)
    end_date: date | None = None
    safety_policy: str | None = None
    active: bool = True


class PrescriptionResponse(ApiModel):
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


class GroupingSelectionRequest(ApiModel):
    time_of_day: time
    existing_schedule_ids: list[int] = []
    mode: str = Field(pattern="^(TOGETHER|SEPARATE|together|separate)$")


class MedicationPlanCreateRequest(ApiModel):
    patient_id: int = Field(gt=0)
    name: str = Field(min_length=1)
    strength: str | None = None
    strength_value: int | None = Field(default=None, gt=0)
    strength_unit: str | None = Field(default=None, pattern="^(mg|mcg|g|IU)$")
    form: str | None = None
    manufacturer: str | None = None
    description: str | None = None
    dose_quantity: int = Field(gt=0)
    frequency: str = Field(
        pattern="^(ONCE_DAILY|TWICE_DAILY|THREE_TIMES_DAILY|EVERY_6_HOURS|EVERY_4_HOURS|AS_NEEDED)$"
    )
    meal_relationship: str = Field(default="NONE", pattern="^(NONE|BEFORE_MEAL|AFTER_MEAL)$")
    instructions: str | None = None
    duration_type: str = Field(default="LIFETIME", pattern="^(LIMITED|LIFETIME)$")
    course_quantity: int | None = Field(default=None, gt=0)
    recurrence_rule: str = Field(pattern="^(DAILY|PRN)$")
    times_of_day: list[time] = []
    start_date: date
    timezone: str = Field(min_length=1)
    end_date: date | None = None
    safety_policy: str | None = None
    grouping: list[GroupingSelectionRequest] = []


class PrescriptionImpactResponse(ApiModel):
    affected_future_dose_count: int
    affected_container_ids: list[str]
    requires_repreparation: bool
    messages: list[str] = []


class MedicationPlanResponse(ApiModel):
    medication_id: int
    prescription_id: int
    schedule_ids: list[int]
    grouping_decision_ids: list[int]
    impact: PrescriptionImpactResponse | None = None


class DispenseItemResponse(ApiModel):
    medication_id: int
    quantity: int


class PreparationEventResponse(ApiModel):
    event_key: str
    due_at: datetime
    items: list[DispenseItemResponse]
    scheduled_dose_ids: list[int]
    assigned_container_id: str | None
    readiness: str


class PreparationMedicationResponse(ApiModel):
    medication_id: int
    medication_name: str
    strength: str | None
    form: str | None
    quantity: int
    notes: str | None
    meal_context: str | None


class PreparationTimeSlotResponse(ApiModel):
    event_key: str
    due_at: datetime
    scheduled_dose_ids: list[int]
    items: list[PreparationMedicationResponse]
    meal_context: str | None
    assigned_container_id: str | None
    readiness: str


class PreparationContainerResponse(ApiModel):
    container_id: str
    state: str
    selectable: bool
    selected: bool
    linked_event_key: str | None
    preparation_due_at: datetime | None
    medication_names: list[str]
    base_position: str | None


class PreparationDetailResponse(ApiModel):
    event: PreparationTimeSlotResponse
    containers: list[PreparationContainerResponse]


class PreparationItemRequest(ApiModel):
    medication_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class PreparationSaveRequest(ApiModel):
    event_key: str = Field(min_length=1)
    items: list[PreparationItemRequest] = Field(min_length=1)
    container_id: str | None = None
    actor_id: str = Field(default="caregiver", min_length=1)
    actor_role: str = Field(default="CAREGIVER", min_length=1)


class PreparationSaveResponse(ApiModel):
    preparation_id: int
    event_key: str
    container_id: str | None
    assigned: bool


class PreparationCalendarResponse(ApiModel):
    dates: list[date]


class PickupCollectedRequest(ApiModel):
    actor_id: str = Field(default="caregiver", min_length=1)
    actor_role: str = Field(default="CAREGIVER", min_length=1)


class StorageAcceptanceRequest(ApiModel):
    container_id: str = Field(min_length=1, max_length=32)
    event_key: str = Field(min_length=1)
    force_storage: bool = False


class StorageAcceptanceResponse(ApiModel):
    container_id: str
    outcome: str
    match_mode: str
    matched_event_key: str | None
    carrier_slot: int | None
    verification_decision: str
    reason: str | None


class PreGateConfirmationResponse(ApiModel):
    confirmation_id: int
    event_key: str
    scheduled_dose_ids: list[int]
    container_id: str
    requested_at: datetime
    expires_at: datetime
    state: str
    advisory_decision: str | None = None
    override_acknowledged: bool = False
    actor_id: str
    actor_role: str


class PreGateConfirmationDecisionRequest(ApiModel):
    approved: bool
    override_mismatch_acknowledged: bool = False
    actor_id: str = Field(default="caregiver", min_length=1)
    actor_role: str = Field(default="CAREGIVER", min_length=1)


class ContainerRecoveryRequest(ApiModel):
    actor_id: str = Field(min_length=1)
    actor_role: str = Field(min_length=1)


class ContainerRecoveryResponse(ApiModel):
    container_id: str
    ejected: bool
    carrier_slot: int
