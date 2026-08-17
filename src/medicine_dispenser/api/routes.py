"""Initial FastAPI routes for persisted Medicine Dispenser state."""

from fastapi import APIRouter, status

from medicine_dispenser.api.schemas import (
    AlertResponse,
    CarouselPositionResponse,
    CarouselResponse,
    CompartmentMedicationResponse,
    CompartmentResponse,
    DeviceResponse,
    HealthResponse,
    MedicationCreateRequest,
    MedicationResponse,
    NextDoseResponse,
    PatientCreateRequest,
    PatientResponse,
    ScheduleCreateRequest,
    ScheduledDoseResponse,
    ScheduleResponse,
)
from medicine_dispenser.application.read_models import (
    CompartmentView,
    MedicationView,
    NextDoseView,
    PatientView,
    ScheduleView,
)
from medicine_dispenser.application.service import MedicineDispenserService
from medicine_dispenser.config.settings import Settings


def _patient_response(patient: PatientView) -> PatientResponse:
    return PatientResponse(
        patient_id=patient.patient_id,
        display_name=patient.display_name,
        timezone=patient.timezone,
        active=patient.active,
    )


def _medication_response(medication: MedicationView) -> MedicationResponse:
    return MedicationResponse(
        medication_id=medication.medication_id,
        name=medication.name,
        strength=medication.strength,
        description=medication.description,
        active=medication.active,
    )


def _schedule_response(schedule: ScheduleView) -> ScheduleResponse:
    return ScheduleResponse(
        schedule_id=schedule.schedule_id,
        patient_id=schedule.patient_id,
        medication_id=schedule.medication_id,
        quantity=schedule.quantity,
        time_of_day=schedule.time_of_day,
        recurrence_rule=schedule.recurrence_rule,
        start_date=schedule.start_date,
        timezone=schedule.timezone,
        end_date=schedule.end_date,
        active=schedule.active,
    )


def _compartment_response(view: CompartmentView) -> CompartmentResponse:
    return CompartmentResponse(
        compartment_id=view.compartment_id,
        lifecycle=view.lifecycle,
        active=view.active,
        carrier_position=view.carrier_position,
        contents=[
            CompartmentMedicationResponse(
                medication_id=content.medication_id,
                quantity=content.quantity,
            )
            for content in view.contents
        ],
    )


def _next_dose_response(view: NextDoseView) -> NextDoseResponse:
    return NextDoseResponse(
        dose=ScheduledDoseResponse(
            scheduled_dose_id=view.dose.scheduled_dose_id,
            schedule_id=view.dose.schedule_id,
            due_at=view.dose.due_at,
            state=view.dose.state,
        ),
        schedule=_schedule_response(view.schedule),
        medication=_medication_response(view.medication),
        compartment_id=view.compartment_id,
    )


def create_router(
    service: MedicineDispenserService,
    settings: Settings,
) -> APIRouter:
    """Create the M1 API router with explicit application-service dependencies."""

    router = APIRouter(prefix="/api")

    @router.get("/health", response_model=HealthResponse)
    def get_health() -> HealthResponse:
        health = service.health()
        return HealthResponse(status=health.status)

    @router.get("/device", response_model=DeviceResponse)
    def get_device() -> DeviceResponse:
        device = service.device()
        return DeviceResponse(
            simulation_mode=settings.simulation_mode,
            installed_compartments=device.installed_compartments,
            carrier_positions=device.carrier_positions,
            maximum_operational_compartments=device.maximum_operational_compartments,
            position_at_station_a=device.position_at_station_a,
        )

    @router.get("/carousel", response_model=CarouselResponse)
    def get_carousel() -> CarouselResponse:
        carousel = service.carousel()
        return CarouselResponse(
            position_at_station_a=carousel.position_at_station_a,
            installed_count=carousel.installed_count,
            maximum_operational_compartments=carousel.maximum_operational_compartments,
            positions=[
                CarouselPositionResponse(
                    position=position.position,
                    position_code=position.position_code,
                    station=position.station,
                    compartment_id=position.compartment_id,
                )
                for position in carousel.positions
            ],
        )

    @router.get("/compartments", response_model=list[CompartmentResponse])
    def list_compartments() -> list[CompartmentResponse]:
        return [_compartment_response(view) for view in service.list_compartments()]

    @router.get("/compartments/{compartment_id}", response_model=CompartmentResponse)
    def get_compartment(compartment_id: str) -> CompartmentResponse:
        return _compartment_response(service.get_compartment(compartment_id))

    @router.get("/patients", response_model=list[PatientResponse])
    def list_patients() -> list[PatientResponse]:
        return [_patient_response(patient) for patient in service.list_patients()]

    @router.post(
        "/patients",
        response_model=PatientResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_patient(request: PatientCreateRequest) -> PatientResponse:
        patient = service.create_patient(
            patient_id=request.patient_id,
            display_name=request.display_name,
            timezone=request.timezone,
            active=request.active,
        )
        return _patient_response(patient)

    @router.get("/medications", response_model=list[MedicationResponse])
    def list_medications() -> list[MedicationResponse]:
        return [_medication_response(medication) for medication in service.list_medications()]

    @router.post(
        "/medications",
        response_model=MedicationResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_medication(request: MedicationCreateRequest) -> MedicationResponse:
        medication = service.create_medication(
            medication_id=request.medication_id,
            name=request.name,
            strength=request.strength,
            description=request.description,
            active=request.active,
        )
        return _medication_response(medication)

    @router.get("/schedules", response_model=list[ScheduleResponse])
    def list_schedules() -> list[ScheduleResponse]:
        return [_schedule_response(schedule) for schedule in service.list_schedules()]

    @router.post(
        "/schedules",
        response_model=ScheduleResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_schedule(request: ScheduleCreateRequest) -> ScheduleResponse:
        schedule = service.create_schedule(
            schedule_id=request.schedule_id,
            patient_id=request.patient_id,
            medication_id=request.medication_id,
            quantity=request.quantity,
            time_of_day=request.time_of_day,
            recurrence_rule=request.recurrence_rule,
            start_date=request.start_date,
            timezone=request.timezone,
            end_date=request.end_date,
            active=request.active,
        )
        return _schedule_response(schedule)

    @router.get("/next-dose", response_model=NextDoseResponse | None)
    def get_next_dose() -> NextDoseResponse | None:
        next_dose = service.next_dose()
        return None if next_dose is None else _next_dose_response(next_dose)

    @router.get("/alerts", response_model=list[AlertResponse])
    def list_alerts() -> list[AlertResponse]:
        return [
            AlertResponse(
                alert_id=alert.alert_id,
                alert_type=alert.alert_type,
                severity=alert.severity,
                message=alert.message,
                created_at=alert.created_at,
                state=alert.state,
            )
            for alert in service.list_alerts()
        ]

    return router
