"""FastAPI application factory for the Medicine Dispenser backend."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from starlette.types import Lifespan

from medicine_dispenser.api.routes import create_router
from medicine_dispenser.application import (
    ApplicationConflictError,
    ApplicationNotFoundError,
    ApplicationValidationError,
    ContainerRecoveryWorkflow,
    ContainerStorageAcceptanceWorkflow,
    DoseOrchestrator,
    MedicationPlanWorkflow,
    MedicineDispenserService,
    PreGateConfirmationService,
    PreparationPlanningService,
    PreparationProjectionService,
    RefillWorkflow,
    SimulatedDoseClockService,
    SimulatorDevelopmentService,
    VisionStatusService,
)
from medicine_dispenser.config.settings import Settings


def create_app(
    *,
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
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    """Create a FastAPI instance around composed application services."""

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    async def validation_error_handler(
        _request: Request,
        error: Exception,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": str(error)},
        )

    async def not_found_error_handler(
        _request: Request,
        error: Exception,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(error)},
        )

    async def conflict_error_handler(
        _request: Request,
        error: Exception,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(error)},
        )

    app.add_exception_handler(ApplicationValidationError, validation_error_handler)
    app.add_exception_handler(ApplicationNotFoundError, not_found_error_handler)
    app.add_exception_handler(ApplicationConflictError, conflict_error_handler)

    app.include_router(
        create_router(
            service,
            settings,
            development_service,
            refill_workflow,
            dose_orchestrator,
            simulated_clock_service,
            vision_status_service,
            medication_plan_workflow,
            preparation_projection,
            preparation_planning,
            storage_acceptance,
            pre_gate_confirmation,
            container_recovery,
        )
    )
    return app
