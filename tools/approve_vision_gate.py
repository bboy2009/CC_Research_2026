"""Record a durable empirical production-vision approval.

Usage:
  python tools/approve_vision_gate.py <validation-reference> <actor-id>
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime

from medicine_dispenser.application.vision_gate_approval import VisionGateApprovalService
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.domain.models import ActorContext
from medicine_dispenser.persistence.database import Database
from medicine_dispenser.persistence.unit_of_work import SqliteUnitOfWork


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python tools/approve_vision_gate.py <validation-reference> <actor-id>")
        return 2
    settings = Settings()
    database = Database(settings.database_path)
    database.initialize()

    def uow_factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    service = VisionGateApprovalService(uow_factory)
    status = service.approve(
        actor=ActorContext(actor_id=sys.argv[2], role="SERVICE"),
        approved_at=datetime.now(UTC),
        validation_reference=sys.argv[1],
    )
    print(
        "Production vision gate approved:",
        status.validation_reference,
        "by",
        status.actor.actor_id if status.actor else "unknown",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
