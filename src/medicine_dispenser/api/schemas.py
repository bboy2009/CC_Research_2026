"""Pydantic request/response contracts for the initial production API."""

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
    position_at_station_a: int


class CarouselPositionResponse(ApiModel):
    position: int
    position_code: str
    station: str
    compartment_id: str | None


class CarouselResponse(ApiModel):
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
