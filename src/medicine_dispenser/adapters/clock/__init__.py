"""Clock adapters."""

from medicine_dispenser.adapters.clock.simulated_clock import SimulatedClock
from medicine_dispenser.adapters.clock.system_clock import SystemClock

__all__ = ["SimulatedClock", "SystemClock"]
