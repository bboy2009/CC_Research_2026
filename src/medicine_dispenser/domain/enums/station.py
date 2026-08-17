"""Fixed Mechanical Design V3 station identifiers."""

from enum import StrEnum


class Station(StrEnum):
    """Fixed stations on the stationary base assembly."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    H = "H"
    I = "I"  # noqa: E741 - Station I is an intentional physical station identifier.
    J = "J"
    K = "K"
    L = "L"

    @property
    def station_index(self) -> int:
        """Return the zero-based logical station index."""

        return ord(self.value) - ord("A")

    @classmethod
    def from_index(cls, index: int) -> "Station":
        """Return a station using cyclic zero-based indexing."""

        members = tuple(cls)
        return members[index % len(members)]


INSPECTION_STATION = Station.A
HANDOFF_STATION = Station.L
