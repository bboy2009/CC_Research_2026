"""Static Base Assembly position identifiers (A-L)."""

from enum import StrEnum


class BasePosition(StrEnum):
    """One fixed position on the static Base Assembly."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    H = "H"
    I = "I"  # noqa: E741
    J = "J"
    K = "K"
    L = "L"

    @property
    def position_index(self) -> int:
        return ord(self.value) - ord("A")

    @property
    def station_index(self) -> int:
        """Historical M0-M6 compatibility alias."""

        return self.position_index

    @classmethod
    def from_index(cls, index: int) -> "BasePosition":
        members = tuple(cls)
        return members[index % len(members)]


INSPECTION_POSITION = BasePosition.A
HANDOFF_POSITION = BasePosition.L
