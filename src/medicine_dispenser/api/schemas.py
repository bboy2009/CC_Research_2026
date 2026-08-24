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
    installed_compartments: int
    carrier_positions: int
    maximum_operational_compartments: int
    position_at_slot_l: int
    position_at_station_a: int
    state: str | None = None
    station_l_state: str | None = None
    station_l_compartment_id: str | None = None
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


class CarouselPositionResponse(ApiModel):
    position: int
    position_code: str
    station: str
    compartment_id: str | None


class CarouselResponse(ApiModel):
    position_at_slot_l: int
    position_at_station_a: int
    installed_count: int
    maximum_operational_compartments: int
    positions: list[CarouselPositionResponse]


class CompartmentMedicationResponse(ApiModel):
    medication_id: int
    quantity: int


class CompartmentResponse(ApiModel):
    compartment_id: str
    lifecycle: str
    active: bool
    carrier_position: int | None
    contents: list[CompartmentMedicationResponse]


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


class MedicationResponse(ApiModel):
    medication_id: int
    name: str
    strength: str | None
    description: str | None
    active: bool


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


class ScheduledDoseResponse(ApiModel):
    scheduled_dose_id: int
    schedule_id: int
    due_at: datetime
    state: str


class NextDoseResponse(ApiModel):
    dose: ScheduledDoseResponse
    schedule: ScheduleResponse
    medication: MedicationResponse
    compartment_id: str | None


class AlertResponse(ApiModel):
    alert_id: int
    alert_type: str
    severity: str
    message: str
    created_at: datetime
    state: str


class SimulatorStatusResponse(ApiModel):
    state: str
    position_at_slot_l: int
    position_at_station_a: int
    station_l_position: int
    station_l_state: str
    station_l_compartment_id: str | None
    lights_on: bool
    active_fault: str | None
    homed: bool
    last_action: str


class SimulatorMoveRequest(ApiModel):
    position: int = Field(ge=1, le=12)
    station: str = Field(min_length=1, max_length=1)


class SimulatorLightRequest(ApiModel):
    on: bool


class SimulatorInsertRequest(ApiModel):
    compartment_id: str = Field(min_length=3)


class SimulatorFaultRequest(ApiModel):
    fault: str = Field(min_length=1)


class SimulatorHandoffRequest(ApiModel):
    state: str = Field(min_length=1)


class LoadContentRequest(BaseModel):
    medication_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class RefillStartRequest(BaseModel):
    compartment_id: str = Field(min_length=3, max_length=32)
    contents: list[LoadContentRequest] = Field(min_length=1)


class RequestedContentResponse(BaseModel):
    medication_id: int
    medication_name: str
    quantity: int


class LoadWorkflowResponse(BaseModel):
    phase: str
    compartment_id: str
    target_position: int
    target_position_code: str
    station_l_state: str
    requested_contents: list[RequestedContentResponse]
    identity_verification: str | None
    medication_verification: str | None
    completed_position: int | None
    next_access_position: int | None
    message: str


class RefillCandidateResponse(BaseModel):
    compartment_id: str
    lifecycle: str


class RefillOverviewResponse(BaseModel):
    needs_refill: list[RefillCandidateResponse]
    active: LoadWorkflowResponse | None


class DoseStatusItemResponse(ApiModel):
    scheduled_dose_id: int
    schedule_id: int
    due_at: datetime
    state: str
    compartment_id: str | None


class DoseWorkflowOverviewResponse(ApiModel):
    now: datetime
    doses: list[DoseStatusItemResponse]


class DoseTickResponse(ApiModel):
    now: datetime
    created_dose_ids: list[int]
    resolved_pickup_ids: list[int]
    processed_dose_ids: list[int]


class ClockAdvanceRequest(ApiModel):
    minutes: int = Field(gt=0, le=10080)
