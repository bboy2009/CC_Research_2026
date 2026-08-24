"""FastAPI routes for product state, M3 refill, and M4 dose simulation."""

from fastapi import APIRouter, status

from medicine_dispenser.api.schemas import (
    AlertResponse,
    CarouselPositionResponse,
    CarouselResponse,
    ClockAdvanceRequest,
    CompartmentMedicationResponse,
    CompartmentResponse,
    DeviceResponse,
    DoseStatusItemResponse,
    DoseTickResponse,
    DoseWorkflowOverviewResponse,
    HealthResponse,
    LoadWorkflowResponse,
    MedicationCreateRequest,
    MedicationResponse,
    NextDoseResponse,
    PatientCreateRequest,
    PatientResponse,
    RefillCandidateResponse,
    RefillOverviewResponse,
    RefillStartRequest,
    RequestedContentResponse,
    ScheduleCreateRequest,
    ScheduledDoseResponse,
    ScheduleResponse,
    SimulatorFaultRequest,
    SimulatorHandoffRequest,
    SimulatorInsertRequest,
    SimulatorLightRequest,
    SimulatorMoveRequest,
    SimulatorStatusResponse,
    VisionStatusResponse,
)
from medicine_dispenser.application.dose_orchestrator import (
    DoseOrchestrator,
    DoseOrchestratorResult,
    DoseWorkflowOverview,
    SimulatedDoseClockService,
)
from medicine_dispenser.application.load_compartment_workflow import LoadWorkflowView
from medicine_dispenser.application.read_models import (
    CompartmentView,
    MedicationView,
    NextDoseView,
    PatientView,
    ScheduleView,
)
from medicine_dispenser.application.refill_workflow import RefillOverviewView, RefillWorkflow
from medicine_dispenser.application.service import MedicineDispenserService
from medicine_dispenser.application.simulator_service import (
    SimulatorDevelopmentService,
    SimulatorStatusView,
)
from medicine_dispenser.application.vision_status import VisionStatusService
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


def _simulator_response(view: SimulatorStatusView) -> SimulatorStatusResponse:
    return SimulatorStatusResponse(
        state=view.state,
        position_at_slot_l=view.position_at_slot_l,
        position_at_station_a=view.position_at_station_a,
        station_l_position=view.station_l_position,
        station_l_state=view.station_l_state,
        station_l_compartment_id=view.station_l_compartment_id,
        lights_on=view.lights_on,
        active_fault=view.active_fault,
        homed=view.homed,
        last_action=view.last_action,
    )


def _load_workflow_response(view: LoadWorkflowView) -> LoadWorkflowResponse:
    return LoadWorkflowResponse(
        phase=view.phase.value,
        compartment_id=view.compartment_id,
        target_position=view.target_position,
        target_position_code=view.target_position_code,
        station_l_state=view.station_l_state,
        requested_contents=[
            RequestedContentResponse(
                medication_id=item.medication_id,
                medication_name=item.medication_name,
                quantity=item.quantity,
            )
            for item in view.requested_contents
        ],
        identity_verification=view.identity_verification,
        medication_verification=view.medication_verification,
        completed_position=view.completed_position,
        next_access_position=view.next_access_position,
        message=view.message,
    )


def _refill_overview_response(view: RefillOverviewView) -> RefillOverviewResponse:
    return RefillOverviewResponse(
        needs_refill=[
            RefillCandidateResponse(
                compartment_id=item.compartment_id,
                lifecycle=item.lifecycle,
            )
            for item in view.needs_refill
        ],
        active=None if view.active is None else _load_workflow_response(view.active),
    )


def _dose_overview_response(view: DoseWorkflowOverview) -> DoseWorkflowOverviewResponse:
    return DoseWorkflowOverviewResponse(
        now=view.now,
        doses=[
            DoseStatusItemResponse(
                scheduled_dose_id=item.scheduled_dose_id,
                schedule_id=item.schedule_id,
                due_at=item.due_at,
                state=item.state,
                compartment_id=item.compartment_id,
            )
            for item in view.doses
        ],
    )


def _dose_tick_response(result: DoseOrchestratorResult) -> DoseTickResponse:
    return DoseTickResponse(
        now=result.now,
        created_dose_ids=list(result.created_dose_ids),
        resolved_pickup_ids=list(result.resolved_pickup_ids),
        processed_dose_ids=list(result.processed_dose_ids),
    )


def create_router(
    service: MedicineDispenserService,
    settings: Settings,
    development_service: SimulatorDevelopmentService | None = None,
    refill_workflow: RefillWorkflow | None = None,
    dose_orchestrator: DoseOrchestrator | None = None,
    simulated_clock_service: SimulatedDoseClockService | None = None,
    vision_status_service: VisionStatusService | None = None,
) -> APIRouter:
    """Create API routes around production services and optional simulator controls."""

    router = APIRouter(prefix="/api")

    @router.get("/health", response_model=HealthResponse)
    def get_health() -> HealthResponse:
        health = service.health()
        return HealthResponse(status=health.status)

    if vision_status_service is not None:

        @router.get("/vision/status", response_model=VisionStatusResponse)
        def get_vision_status() -> VisionStatusResponse:
            view = vision_status_service.status()
            return VisionStatusResponse(
                mode=view.mode,
                provider=view.provider,
                primary_model=view.primary_model,
                fallback_model=view.fallback_model,
                fallback_confidence_threshold=view.fallback_confidence_threshold,
                calibrated_medications=view.calibrated_medications,
                minimum_confidence=view.minimum_confidence,
                gating_enabled=view.gating_enabled,
                identity_mode=view.identity_mode,
                note=view.note,
            )

    @router.get("/device", response_model=DeviceResponse)
    def get_device() -> DeviceResponse:
        device = service.device()
        simulator = None if development_service is None else development_service.status()
        return DeviceResponse(
            simulation_mode=settings.simulation_mode,
            installed_compartments=device.installed_compartments,
            carrier_positions=device.carrier_positions,
            maximum_operational_compartments=device.maximum_operational_compartments,
            position_at_slot_l=device.position_at_slot_l,
            position_at_station_a=device.position_at_station_a,
            state=None if simulator is None else simulator.state,
            station_l_state=None if simulator is None else simulator.station_l_state,
            station_l_compartment_id=(
                None if simulator is None else simulator.station_l_compartment_id
            ),
            lights_on=None if simulator is None else simulator.lights_on,
            active_fault=None if simulator is None else simulator.active_fault,
            homed=None if simulator is None else simulator.homed,
            last_action=None if simulator is None else simulator.last_action,
        )

    @router.get("/carousel", response_model=CarouselResponse)
    def get_carousel() -> CarouselResponse:
        carousel = service.carousel()
        return CarouselResponse(
            position_at_slot_l=carousel.position_at_slot_l,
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
        return [_medication_response(item) for item in service.list_medications()]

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
        return [_schedule_response(item) for item in service.list_schedules()]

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

    if refill_workflow is not None:

        @router.get("/refill", response_model=RefillOverviewResponse)
        def refill_overview() -> RefillOverviewResponse:
            return _refill_overview_response(refill_workflow.overview())

        @router.post("/refill/start", response_model=LoadWorkflowResponse)
        def refill_start(request: RefillStartRequest) -> LoadWorkflowResponse:
            view = refill_workflow.start(
                compartment_id=request.compartment_id,
                contents=[(item.medication_id, item.quantity) for item in request.contents],
            )
            return _load_workflow_response(view)

        @router.post("/refill/observe-insertion", response_model=LoadWorkflowResponse)
        def refill_observe_insertion() -> LoadWorkflowResponse:
            return _load_workflow_response(refill_workflow.observe_insertion())

        @router.post("/refill/verify", response_model=LoadWorkflowResponse)
        def refill_verify() -> LoadWorkflowResponse:
            return _load_workflow_response(refill_workflow.verify_and_complete())

        @router.post("/refill/clear", response_model=RefillOverviewResponse)
        def refill_clear() -> RefillOverviewResponse:
            return _refill_overview_response(refill_workflow.clear())

    if dose_orchestrator is not None:

        @router.get("/dose-workflow", response_model=DoseWorkflowOverviewResponse)
        def dose_workflow_overview() -> DoseWorkflowOverviewResponse:
            return _dose_overview_response(dose_orchestrator.overview())

        @router.post("/dose-workflow/tick", response_model=DoseTickResponse)
        def dose_workflow_tick() -> DoseTickResponse:
            return _dose_tick_response(dose_orchestrator.tick())

    if simulated_clock_service is not None:

        @router.post("/development/clock/advance", response_model=DoseTickResponse)
        def development_clock_advance(request: ClockAdvanceRequest) -> DoseTickResponse:
            return _dose_tick_response(simulated_clock_service.advance_minutes(request.minutes))

    if settings.simulation_mode and development_service is not None:

        @router.get("/development/status", response_model=SimulatorStatusResponse)
        def development_status() -> SimulatorStatusResponse:
            return _simulator_response(development_service.status())

        @router.post("/development/home", response_model=SimulatorStatusResponse)
        def development_home() -> SimulatorStatusResponse:
            return _simulator_response(development_service.home())

        @router.post("/development/rotate/cw", response_model=SimulatorStatusResponse)
        def development_rotate_clockwise() -> SimulatorStatusResponse:
            return _simulator_response(development_service.rotate_clockwise())

        @router.post("/development/rotate/ccw", response_model=SimulatorStatusResponse)
        def development_rotate_counter_clockwise() -> SimulatorStatusResponse:
            return _simulator_response(development_service.rotate_counter_clockwise())

        @router.post("/development/move", response_model=SimulatorStatusResponse)
        def development_move(request: SimulatorMoveRequest) -> SimulatorStatusResponse:
            return _simulator_response(
                development_service.move(
                    position=request.position,
                    station=request.station,
                )
            )

        @router.post("/development/light", response_model=SimulatorStatusResponse)
        def development_light(request: SimulatorLightRequest) -> SimulatorStatusResponse:
            return _simulator_response(development_service.set_lighting(on=request.on))

        @router.post("/development/insert", response_model=SimulatorStatusResponse)
        def development_insert(request: SimulatorInsertRequest) -> SimulatorStatusResponse:
            return _simulator_response(
                development_service.insert_compartment(request.compartment_id)
            )

        @router.post("/development/eject", response_model=SimulatorStatusResponse)
        def development_eject() -> SimulatorStatusResponse:
            return _simulator_response(development_service.eject_compartment())

        @router.post("/development/remove", response_model=SimulatorStatusResponse)
        def development_remove() -> SimulatorStatusResponse:
            return _simulator_response(development_service.remove_compartment())

        @router.post("/development/fault", response_model=SimulatorStatusResponse)
        def development_fault(request: SimulatorFaultRequest) -> SimulatorStatusResponse:
            return _simulator_response(development_service.inject_fault(request.fault))

        @router.post("/development/handoff", response_model=SimulatorStatusResponse)
        def development_handoff(
            request: SimulatorHandoffRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.force_handoff_state(request.state))

        @router.post("/development/recover", response_model=SimulatorStatusResponse)
        def development_recover() -> SimulatorStatusResponse:
            return _simulator_response(development_service.recover())

        @router.post("/development/reset", response_model=SimulatorStatusResponse)
        def development_reset() -> SimulatorStatusResponse:
            return _simulator_response(development_service.reset_all())

        # Simulation-only V4 golden-scenario harness. These endpoints deliberately
        # expose transient Insert/Store/Check/Dispense states so automated UI QA can
        # reproduce the source-design scenario tables step by step.
        @router.post("/development/qa/insert", response_model=SimulatorStatusResponse)
        def development_qa_insert(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_insert_only(request.compartment_id))

        @router.post("/development/qa/store", response_model=SimulatorStatusResponse)
        def development_qa_store() -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_store())

        @router.post("/development/qa/check", response_model=SimulatorStatusResponse)
        def development_qa_check(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_check_at_a(request.compartment_id))

        @router.post("/development/qa/dispense", response_model=SimulatorStatusResponse)
        def development_qa_dispense(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_dispense_at_l(request.compartment_id))

        @router.post("/development/qa/fail", response_model=SimulatorStatusResponse)
        def development_qa_fail(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_fail_check(request.compartment_id))

        @router.post("/development/qa/consume", response_model=SimulatorStatusResponse)
        def development_qa_consume(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(
                development_service.qa_consume_or_timeout(request.compartment_id)
            )

        @router.post("/development/qa/remove", response_model=SimulatorStatusResponse)
        def development_qa_remove(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_remove(request.compartment_id))

    return router
