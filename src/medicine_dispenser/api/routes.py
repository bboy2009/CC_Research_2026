"""FastAPI routes for product state, M3 refill, and M4 dose simulation."""

from datetime import date

from fastapi import APIRouter, status

from medicine_dispenser.api.schemas import (
    AlertResponse,
    CarouselResponse,
    CarouselSlotResponse,
    ClockAdvanceRequest,
    ContainerMedicationResponse,
    ContainerRecoveryRequest,
    ContainerRecoveryResponse,
    ContainerResponse,
    DeviceResponse,
    DispenseGroupingDecisionCreateRequest,
    DispenseGroupingDecisionResponse,
    DispenseItemResponse,
    DoseEventStatusItemResponse,
    DoseStatusItemResponse,
    DoseTickResponse,
    DoseWorkflowOverviewResponse,
    HealthResponse,
    LoadWorkflowResponse,
    MedicationCreateRequest,
    MedicationPlanCreateRequest,
    MedicationPlanResponse,
    MedicationResponse,
    NextDoseResponse,
    PatientCreateRequest,
    PatientResponse,
    PickupCollectedRequest,
    PreGateConfirmationDecisionRequest,
    PreGateConfirmationResponse,
    PreparationCalendarResponse,
    PreparationContainerResponse,
    PreparationDetailResponse,
    PreparationEventResponse,
    PreparationMedicationResponse,
    PreparationSaveRequest,
    PreparationSaveResponse,
    PreparationTimeSlotResponse,
    PrescriptionCreateRequest,
    PrescriptionImpactResponse,
    PrescriptionResponse,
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
    StorageAcceptanceRequest,
    StorageAcceptanceResponse,
    VisionStatusResponse,
)
from medicine_dispenser.application.container_recovery import ContainerRecoveryWorkflow
from medicine_dispenser.application.container_storage_acceptance import (
    ContainerStorageAcceptanceWorkflow,
)
from medicine_dispenser.application.dose_orchestrator import (
    DoseOrchestrator,
    DoseOrchestratorResult,
    DoseWorkflowOverview,
    SimulatedDoseClockService,
)
from medicine_dispenser.application.load_container_workflow import LoadWorkflowView
from medicine_dispenser.application.medication_plan_workflow import (
    GroupingSelection,
    MedicationPlanWorkflow,
)
from medicine_dispenser.application.pre_gate_confirmation import PreGateConfirmationService
from medicine_dispenser.application.preparation_planning import (
    PreparationPlanningService,
    PreparationTimeSlotView,
)
from medicine_dispenser.application.preparation_projection import PreparationProjectionService
from medicine_dispenser.application.read_models import (
    ContainerView,
    DispenseGroupingDecisionView,
    MedicationView,
    NextDoseView,
    PatientView,
    PrescriptionView,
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
from medicine_dispenser.domain.enums import DispenseGroupingMode, StorageMatchMode
from medicine_dispenser.domain.models import ActorContext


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
        form=medication.form,
        manufacturer=medication.manufacturer,
        strength_value=medication.strength_value,
        strength_unit=medication.strength_unit,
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
        prescription_id=schedule.prescription_id,
        frequency=schedule.frequency,
        meal_relationship=schedule.meal_relationship,
        instructions=schedule.instructions,
        duration_type=schedule.duration_type,
        course_quantity=schedule.course_quantity,
    )


def _grouping_response(view: DispenseGroupingDecisionView) -> DispenseGroupingDecisionResponse:
    return DispenseGroupingDecisionResponse(
        grouping_decision_id=view.grouping_decision_id,
        patient_id=view.patient_id,
        schedule_ids=list(view.schedule_ids),
        grouping_key=view.grouping_key,
        mode=view.mode,
        effective_from=view.effective_from,
        active=view.active,
    )


def _container_response(view: ContainerView) -> ContainerResponse:
    return ContainerResponse(
        container_id=view.container_id,
        lifecycle=view.lifecycle,
        active=view.active,
        carrier_slot=view.carrier_slot,
        contents=[
            ContainerMedicationResponse(
                medication_id=content.medication_id,
                quantity=content.quantity,
            )
            for content in view.contents
        ],
        content_validity=view.content_validity,
        assignment_state=view.assignment_state,
        placement_trust=view.placement_trust,
        storage_outcome=view.storage_outcome,
        storage_reason=view.storage_reason,
        recovery_needed=view.recovery_needed,
        recovery_reason=view.recovery_reason,
    )


def _prescription_response(view: PrescriptionView) -> PrescriptionResponse:
    return PrescriptionResponse(
        prescription_id=view.prescription_id,
        patient_id=view.patient_id,
        medication_id=view.medication_id,
        dose_quantity=view.dose_quantity,
        frequency=view.frequency,
        instructions=view.instructions,
        start_date=view.start_date,
        timezone=view.timezone,
        end_date=view.end_date,
        safety_policy=view.safety_policy,
        active=view.active,
        meal_relationship=view.meal_relationship,
        duration_type=view.duration_type,
        course_quantity=view.course_quantity,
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
        container_id=view.container_id,
    )


def _simulator_response(view: SimulatorStatusView) -> SimulatorStatusResponse:
    return SimulatorStatusResponse(
        state=view.state,
        slot_at_position_l=view.slot_at_position_l,
        slot_at_position_a=view.slot_at_position_a,
        position_l_slot=view.position_l_slot,
        position_l_state=view.position_l_state,
        position_l_container_id=view.position_l_container_id,
        lights_on=view.lights_on,
        active_fault=view.active_fault,
        homed=view.homed,
        last_action=view.last_action,
    )


def _load_workflow_response(view: LoadWorkflowView) -> LoadWorkflowResponse:
    return LoadWorkflowResponse(
        phase=view.phase.value,
        container_id=view.container_id,
        target_slot=view.target_slot,
        target_slot_code=view.target_slot_code,
        position_l_state=view.position_l_state,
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
        completed_slot=view.completed_slot,
        next_access_slot=view.next_access_slot,
        message=view.message,
    )


def _refill_overview_response(view: RefillOverviewView) -> RefillOverviewResponse:
    return RefillOverviewResponse(
        needs_refill=[
            RefillCandidateResponse(
                container_id=item.container_id,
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
                container_id=item.container_id,
            )
            for item in view.doses
        ],
        events=[
            DoseEventStatusItemResponse(
                event_key=item.event_key,
                scheduled_dose_ids=list(item.scheduled_dose_ids),
                due_at=item.due_at,
                state=item.state,
                container_id=item.container_id,
            )
            for item in view.events
        ],
    )


def _dose_tick_response(result: DoseOrchestratorResult) -> DoseTickResponse:
    return DoseTickResponse(
        now=result.now,
        created_dose_ids=list(result.created_dose_ids),
        resolved_pickup_ids=list(result.resolved_pickup_ids),
        processed_dose_ids=list(result.processed_dose_ids),
    )


def _preparation_time_slot_response(
    view: PreparationTimeSlotView,
) -> PreparationTimeSlotResponse:
    return PreparationTimeSlotResponse(
        event_key=view.event_key,
        due_at=view.due_at,
        scheduled_dose_ids=list(view.scheduled_dose_ids),
        items=[
            PreparationMedicationResponse(
                medication_id=item.medication_id,
                medication_name=item.medication_name,
                strength=item.strength,
                form=item.form,
                quantity=item.quantity,
                notes=item.notes,
                meal_context=item.meal_context,
            )
            for item in view.items
        ],
        meal_context=view.meal_context,
        assigned_container_id=view.assigned_container_id,
        readiness=view.readiness,
    )


def create_router(
    service: MedicineDispenserService,
    settings: Settings,
    development_service: SimulatorDevelopmentService | None = None,
    refill_workflow: RefillWorkflow | None = None,
    dose_orchestrator: DoseOrchestrator | None = None,
    simulated_clock_service: SimulatedDoseClockService | None = None,
    vision_status_service: VisionStatusService | None = None,
    medication_plan_workflow: MedicationPlanWorkflow | None = None,
    preparation_projection: PreparationProjectionService | None = None,
    preparation_planning: PreparationPlanningService | None = None,
    storage_acceptance: ContainerStorageAcceptanceWorkflow | None = None,
    pre_gate_confirmation: PreGateConfirmationService | None = None,
    container_recovery: ContainerRecoveryWorkflow | None = None,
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
            installed_containers=device.installed_containers,
            carrier_slots=device.carrier_slots,
            maximum_operational_containers=device.maximum_operational_containers,
            slot_at_position_l=device.slot_at_position_l,
            slot_at_position_a=device.slot_at_position_a,
            state=None if simulator is None else simulator.state,
            position_l_state=None if simulator is None else simulator.position_l_state,
            position_l_container_id=(
                None if simulator is None else simulator.position_l_container_id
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
            slot_at_position_l=carousel.slot_at_position_l,
            slot_at_position_a=carousel.slot_at_position_a,
            installed_count=carousel.installed_count,
            maximum_operational_containers=carousel.maximum_operational_containers,
            installable_headroom=carousel.installable_headroom,
            slots=[
                CarouselSlotResponse(
                    slot=slot.slot,
                    slot_code=slot.slot_code,
                    base_position=slot.base_position,
                    container_id=slot.container_id,
                )
                for slot in carousel.slots
            ],
        )

    @router.get("/containers", response_model=list[ContainerResponse])
    def list_containers() -> list[ContainerResponse]:
        return [_container_response(view) for view in service.list_containers()]

    @router.get("/containers/{container_id}", response_model=ContainerResponse)
    def get_container(container_id: str) -> ContainerResponse:
        return _container_response(service.get_container(container_id))

    if container_recovery is not None:

        @router.post(
            "/containers/{container_id}/eject-for-reprepare",
            response_model=ContainerRecoveryResponse,
        )
        def eject_container_for_reprepare(
            container_id: str, request: ContainerRecoveryRequest
        ) -> ContainerRecoveryResponse:
            result = container_recovery.eject_for_reprepare(
                container_id=container_id,
                actor=ActorContext(actor_id=request.actor_id, role=request.actor_role),
            )
            return ContainerRecoveryResponse(
                container_id=result.container_id,
                ejected=result.ejected,
                carrier_slot=result.carrier_slot,
            )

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
            form=request.form,
            manufacturer=request.manufacturer,
            strength_value=request.strength_value,
            strength_unit=request.strength_unit,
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
            prescription_id=request.prescription_id,
        )
        return _schedule_response(schedule)

    @router.get("/prescriptions", response_model=list[PrescriptionResponse])
    def list_prescriptions() -> list[PrescriptionResponse]:
        return [_prescription_response(item) for item in service.list_prescriptions()]

    @router.post(
        "/prescriptions",
        response_model=PrescriptionResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_prescription(request: PrescriptionCreateRequest) -> PrescriptionResponse:
        return _prescription_response(
            service.create_prescription(
                patient_id=request.patient_id,
                medication_id=request.medication_id,
                dose_quantity=request.dose_quantity,
                frequency=request.frequency,
                instructions=request.instructions,
                start_date=request.start_date,
                timezone=request.timezone,
                end_date=request.end_date,
                safety_policy=request.safety_policy,
                active=request.active,
            )
        )

    if medication_plan_workflow is not None:

        @router.post(
            "/medication-plans",
            response_model=MedicationPlanResponse,
            status_code=status.HTTP_201_CREATED,
        )
        def create_medication_plan(request: MedicationPlanCreateRequest) -> MedicationPlanResponse:
            grouping = tuple(
                GroupingSelection(
                    time_of_day=item.time_of_day,
                    existing_schedule_ids=tuple(item.existing_schedule_ids),
                    mode=DispenseGroupingMode(item.mode.upper()),
                )
                for item in request.grouping
            )
            result = medication_plan_workflow.create(
                patient_id=request.patient_id,
                name=request.name,
                strength=request.strength,
                form=request.form,
                description=request.description,
                dose_quantity=request.dose_quantity,
                frequency=request.frequency,
                instructions=request.instructions,
                recurrence_rule=request.recurrence_rule,
                strength_value=request.strength_value,
                strength_unit=request.strength_unit,
                manufacturer=request.manufacturer,
                meal_relationship=request.meal_relationship,
                duration_type=request.duration_type,
                course_quantity=request.course_quantity,
                times_of_day=tuple(request.times_of_day),
                start_date=request.start_date,
                timezone=request.timezone,
                end_date=request.end_date,
                safety_policy=request.safety_policy,
                grouping=grouping,
            )
            return MedicationPlanResponse(
                medication_id=result.medication_id,
                prescription_id=result.prescription_id,
                schedule_ids=list(result.schedule_ids),
                grouping_decision_ids=list(result.grouping_decision_ids),
            )

        @router.post(
            "/medication-plans/{prescription_id}/impact",
            response_model=PrescriptionImpactResponse,
        )
        def preview_medication_plan_update(
            prescription_id: int, request: MedicationPlanCreateRequest
        ) -> PrescriptionImpactResponse:
            grouping = tuple(
                GroupingSelection(
                    time_of_day=item.time_of_day,
                    existing_schedule_ids=tuple(item.existing_schedule_ids),
                    mode=DispenseGroupingMode(item.mode.upper()),
                )
                for item in request.grouping
            )
            impact = medication_plan_workflow.preview_update(
                prescription_id,
                **request.model_dump(exclude={"grouping", "times_of_day"}),
                grouping=grouping,
                times_of_day=tuple(request.times_of_day),
            )
            return PrescriptionImpactResponse(
                affected_future_dose_count=impact.affected_future_dose_count,
                affected_container_ids=list(impact.affected_container_ids),
                requires_repreparation=impact.requires_repreparation,
                messages=list(impact.messages),
            )

        @router.put(
            "/medication-plans/{prescription_id}",
            response_model=MedicationPlanResponse,
        )
        def update_medication_plan(
            prescription_id: int, request: MedicationPlanCreateRequest
        ) -> MedicationPlanResponse:
            grouping = tuple(
                GroupingSelection(
                    time_of_day=item.time_of_day,
                    existing_schedule_ids=tuple(item.existing_schedule_ids),
                    mode=DispenseGroupingMode(item.mode.upper()),
                )
                for item in request.grouping
            )
            payload = request.model_dump(exclude={"grouping", "times_of_day"})
            result = medication_plan_workflow.update(
                prescription_id,
                **payload,
                grouping=grouping,
                times_of_day=tuple(request.times_of_day),
            )
            impact = result.impact
            return MedicationPlanResponse(
                medication_id=result.medication_id,
                prescription_id=result.prescription_id,
                schedule_ids=list(result.schedule_ids),
                grouping_decision_ids=list(result.grouping_decision_ids),
                impact=None
                if impact is None
                else PrescriptionImpactResponse(
                    affected_future_dose_count=impact.affected_future_dose_count,
                    affected_container_ids=list(impact.affected_container_ids),
                    requires_repreparation=impact.requires_repreparation,
                    messages=list(impact.messages),
                ),
            )

    if preparation_planning is not None:

        @router.get(
            "/preparation/calendar/{year}/{month}",
            response_model=PreparationCalendarResponse,
        )
        def preparation_calendar(year: int, month: int) -> PreparationCalendarResponse:
            return PreparationCalendarResponse(
                dates=list(preparation_planning.month_has_events(year=year, month=month))
            )

        @router.get(
            "/preparation/dates/{target_date}/time-slots",
            response_model=list[PreparationTimeSlotResponse],
        )
        def preparation_time_slots(target_date: date) -> list[PreparationTimeSlotResponse]:
            return [
                _preparation_time_slot_response(item)
                for item in preparation_planning.time_slots(target_date)
            ]

        @router.get(
            "/preparation/detail",
            response_model=PreparationDetailResponse,
        )
        def preparation_detail(event_key: str) -> PreparationDetailResponse:
            detail = preparation_planning.detail(event_key)
            return PreparationDetailResponse(
                event=_preparation_time_slot_response(detail.event),
                containers=[
                    PreparationContainerResponse(
                        container_id=item.container_id,
                        state=item.state,
                        selectable=item.selectable,
                        selected=item.selected,
                        linked_event_key=item.linked_event_key,
                        preparation_due_at=item.preparation_due_at,
                        medication_names=list(item.medication_names),
                        base_position=item.base_position,
                    )
                    for item in detail.containers
                ],
            )

        @router.put(
            "/preparation/plan",
            response_model=PreparationSaveResponse,
        )
        def save_preparation_plan(request: PreparationSaveRequest) -> PreparationSaveResponse:
            result = preparation_planning.save(
                event_key=request.event_key,
                items=tuple((item.medication_id, item.quantity) for item in request.items),
                container_id=request.container_id,
                actor_id=request.actor_id,
                actor_role=request.actor_role,
            )
            return PreparationSaveResponse(
                preparation_id=result.preparation_id,
                event_key=result.event_key,
                container_id=result.container_id,
                assigned=result.assigned,
            )

    if preparation_projection is not None:

        @router.get("/preparation/events", response_model=list[PreparationEventResponse])
        def list_preparation_events() -> list[PreparationEventResponse]:
            return [
                PreparationEventResponse(
                    event_key=item.event_key,
                    due_at=item.due_at,
                    items=[
                        DispenseItemResponse(
                            medication_id=dispense_item.medication_id,
                            quantity=dispense_item.quantity,
                        )
                        for dispense_item in item.items
                    ],
                    scheduled_dose_ids=list(item.scheduled_dose_ids),
                    assigned_container_id=item.assigned_container_id,
                    readiness=item.readiness,
                )
                for item in preparation_projection.events()
            ]

    if storage_acceptance is not None:

        @router.post("/storage-acceptance/manual", response_model=StorageAcceptanceResponse)
        def manual_storage_acceptance(
            request: StorageAcceptanceRequest,
        ) -> StorageAcceptanceResponse:
            result = storage_acceptance.accept(
                container_id=request.container_id,
                mode=StorageMatchMode.MANUAL,
                manual_event_key=request.event_key,
                force_storage=request.force_storage,
                assignment_source="NORMAL_INSERTION",
            )
            return StorageAcceptanceResponse(
                container_id=result.container_id,
                outcome=result.outcome.value,
                match_mode=result.match_mode.value,
                matched_event_key=result.matched_event_key,
                carrier_slot=result.carrier_slot,
                verification_decision=result.verification_decision,
                reason=result.reason,
            )

    @router.get(
        "/grouping-decisions",
        response_model=list[DispenseGroupingDecisionResponse],
    )
    def list_grouping_decisions() -> list[DispenseGroupingDecisionResponse]:
        return [_grouping_response(item) for item in service.list_grouping_decisions()]

    @router.post(
        "/grouping-decisions",
        response_model=DispenseGroupingDecisionResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_grouping_decision(
        request: DispenseGroupingDecisionCreateRequest,
    ) -> DispenseGroupingDecisionResponse:
        view = service.create_grouping_decision(
            grouping_decision_id=request.grouping_decision_id,
            patient_id=request.patient_id,
            schedule_ids=tuple(request.schedule_ids),
            grouping_key=request.grouping_key,
            mode=request.mode,
            effective_from=request.effective_from,
            active=request.active,
        )
        return _grouping_response(view)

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
                container_id=request.container_id,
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

        @router.post("/doses/{scheduled_dose_id}/collected")
        def mark_dose_collected(
            scheduled_dose_id: int,
            request: PickupCollectedRequest,
        ) -> dict[str, int]:
            pickup_event_id = dose_orchestrator.mark_collected(
                scheduled_dose_id,
                ActorContext(actor_id=request.actor_id, role=request.actor_role),
            )
            return {"pickup_event_id": pickup_event_id}

    if pre_gate_confirmation is not None:

        @router.get("/pre-gate-confirmations", response_model=list[PreGateConfirmationResponse])
        def list_pre_gate_confirmations() -> list[PreGateConfirmationResponse]:
            return [
                PreGateConfirmationResponse(
                    confirmation_id=item.confirmation_id,
                    event_key=item.event_key,
                    scheduled_dose_ids=list(item.scheduled_dose_ids),
                    container_id=item.container_id,
                    requested_at=item.requested_at,
                    expires_at=item.expires_at,
                    state=item.state.value,
                    advisory_decision=item.advisory_decision,
                    override_acknowledged=item.override_acknowledged,
                    actor_id=item.actor.actor_id,
                    actor_role=item.actor.role,
                )
                for item in pre_gate_confirmation.pending()
            ]

        @router.post(
            "/pre-gate-confirmations/{confirmation_id}/decision",
            response_model=PreGateConfirmationResponse,
        )
        def decide_pre_gate_confirmation(
            confirmation_id: int,
            request: PreGateConfirmationDecisionRequest,
        ) -> PreGateConfirmationResponse:
            item = pre_gate_confirmation.decide(
                confirmation_id,
                approved=request.approved,
                actor=ActorContext(actor_id=request.actor_id, role=request.actor_role),
                override_mismatch_acknowledged=request.override_mismatch_acknowledged,
            )
            if dose_orchestrator is not None:
                dose_orchestrator.tick()
            return PreGateConfirmationResponse(
                confirmation_id=item.confirmation_id,
                event_key=item.event_key,
                scheduled_dose_ids=list(item.scheduled_dose_ids),
                container_id=item.container_id,
                requested_at=item.requested_at,
                expires_at=item.expires_at,
                state=item.state.value,
                advisory_decision=item.advisory_decision,
                override_acknowledged=item.override_acknowledged,
                actor_id=item.actor.actor_id,
                actor_role=item.actor.role,
            )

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
                    slot=request.slot,
                    base_position=request.base_position,
                )
            )

        @router.post("/development/light", response_model=SimulatorStatusResponse)
        def development_light(request: SimulatorLightRequest) -> SimulatorStatusResponse:
            return _simulator_response(development_service.set_lighting(on=request.on))

        @router.post("/development/insert", response_model=SimulatorStatusResponse)
        def development_insert(request: SimulatorInsertRequest) -> SimulatorStatusResponse:
            return _simulator_response(development_service.insert_container(request.container_id))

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
            return _simulator_response(development_service.qa_insert_only(request.container_id))

        @router.post("/development/qa/store", response_model=SimulatorStatusResponse)
        def development_qa_store() -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_store())

        @router.post("/development/qa/check", response_model=SimulatorStatusResponse)
        def development_qa_check(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_check_at_a(request.container_id))

        @router.post("/development/qa/dispense", response_model=SimulatorStatusResponse)
        def development_qa_dispense(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_dispense_at_l(request.container_id))

        @router.post("/development/qa/fail", response_model=SimulatorStatusResponse)
        def development_qa_fail(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_fail_check(request.container_id))

        @router.post("/development/qa/consume", response_model=SimulatorStatusResponse)
        def development_qa_consume(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(
                development_service.qa_consume_or_timeout(request.container_id)
            )

        @router.post("/development/qa/remove", response_model=SimulatorStatusResponse)
        def development_qa_remove(
            request: SimulatorInsertRequest,
        ) -> SimulatorStatusResponse:
            return _simulator_response(development_service.qa_remove(request.container_id))

    return router
