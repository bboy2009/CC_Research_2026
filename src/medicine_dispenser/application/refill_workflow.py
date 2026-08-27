"""Caregiver refill coordination around the single active Base-Position-L load workflow."""

from dataclasses import dataclass

from medicine_dispenser.application.load_container_workflow import (
    LoadContainerWorkflow,
    LoadWorkflowView,
)
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import ContainerLifecycle


@dataclass(frozen=True, slots=True)
class RefillCandidateView:
    container_id: str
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
        loader: LoadContainerWorkflow,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._loader = loader

    def overview(self) -> RefillOverviewView:
        with self._unit_of_work_factory() as uow:
            candidates = tuple(
                RefillCandidateView(
                    container_id=item.c_id,
                    lifecycle=item.lifecycle.value,
                )
                for item in uow.containers.list_all()
                if item.lifecycle
                in {
                    ContainerLifecycle.AVAILABLE_EMPTY,
                    ContainerLifecycle.REMOVED,
                    ContainerLifecycle.RETURNED,
                    ContainerLifecycle.ERROR,
                }
            )
        return RefillOverviewView(needs_refill=candidates, active=self._loader.status())

    def start(self, *, container_id: str, contents: list[tuple[int, int]]) -> LoadWorkflowView:
        return self._loader.begin(container_id=container_id, contents=contents)

    def observe_insertion(self) -> LoadWorkflowView:
        return self._loader.observe_insertion()

    def verify_and_complete(self) -> LoadWorkflowView:
        return self._loader.verify_and_complete()

    def clear(self) -> RefillOverviewView:
        self._loader.clear()
        return self.overview()
