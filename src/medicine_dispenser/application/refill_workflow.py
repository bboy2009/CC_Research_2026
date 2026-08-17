"""Caregiver refill coordination around the single active Station-L load workflow."""

from dataclasses import dataclass

from medicine_dispenser.application.load_compartment_workflow import (
    LoadCompartmentWorkflow,
    LoadWorkflowView,
)
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import CompartmentLifecycle


@dataclass(frozen=True, slots=True)
class RefillCandidateView:
    compartment_id: str
    lifecycle: str


@dataclass(frozen=True, slots=True)
class RefillOverviewView:
    needs_refill: tuple[RefillCandidateView, ...]
    active: LoadWorkflowView | None


class RefillWorkflow:
    """Expose arbitrary-order return/refill without coupling C-ID to carrier order."""

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        loader: LoadCompartmentWorkflow,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._loader = loader

    def overview(self) -> RefillOverviewView:
        with self._unit_of_work_factory() as uow:
            candidates = tuple(
                RefillCandidateView(
                    compartment_id=item.c_id,
                    lifecycle=item.lifecycle.value,
                )
                for item in uow.compartments.list_all()
                if item.lifecycle
                in {
                    CompartmentLifecycle.AVAILABLE_EMPTY,
                    CompartmentLifecycle.REMOVED,
                    CompartmentLifecycle.RETURNED,
                    CompartmentLifecycle.ERROR,
                }
            )
        return RefillOverviewView(needs_refill=candidates, active=self._loader.status())

    def start(self, *, compartment_id: str, contents: list[tuple[int, int]]) -> LoadWorkflowView:
        return self._loader.begin(compartment_id=compartment_id, contents=contents)

    def observe_insertion(self) -> LoadWorkflowView:
        return self._loader.observe_insertion()

    def verify_and_complete(self) -> LoadWorkflowView:
        return self._loader.verify_and_complete()

    def clear(self) -> RefillOverviewView:
        self._loader.clear()
        return self.overview()
