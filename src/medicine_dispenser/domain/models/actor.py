"""Minimal actor/session context required before full authentication exists."""

from dataclasses import dataclass

from medicine_dispenser.domain.models._validation import require_non_empty


@dataclass(frozen=True, slots=True)
class ActorContext:
    actor_id: str
    role: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "actor_id", require_non_empty(self.actor_id, "actor_id"))
        object.__setattr__(self, "role", require_non_empty(self.role, "role").upper())


SYSTEM_ACTOR = ActorContext(actor_id="system", role="SYSTEM")
