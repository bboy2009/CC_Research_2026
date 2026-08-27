"""Historical import shim. New production code uses load_container_workflow."""

from medicine_dispenser.application.load_container_workflow import *  # noqa: F403
from medicine_dispenser.application.load_container_workflow import (
    LoadContainerWorkflow as LoadCompartmentWorkflow,
)

__all__ = ["LoadCompartmentWorkflow"]
