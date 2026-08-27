"""SQLite Container repository."""

import sqlite3

from medicine_dispenser.domain.enums import (
    ContainerContentValidity,
    ContainerLifecycle,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import Container
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_bool,
    serialize_bool,
)


class ContainerRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, container: Container) -> None:
        self._connection.execute(
            """
            INSERT INTO container(
                container_id, lifecycle, content_validity, active,
                storage_outcome, storage_reason
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(container_id) DO UPDATE SET
                lifecycle = excluded.lifecycle,
                content_validity = excluded.content_validity,
                active = excluded.active,
                storage_outcome = excluded.storage_outcome,
                storage_reason = excluded.storage_reason
            """,
            (
                container.container_id,
                container.lifecycle.value,
                container.content_validity.value,
                serialize_bool(container.active),
                None if container.storage_outcome is None else container.storage_outcome.value,
                container.storage_reason,
            ),
        )

    def get(self, container_id: str) -> Container | None:
        normalized = Container(container_id).c_id
        row = self._connection.execute(
            "SELECT * FROM container WHERE container_id = ?",
            (normalized,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def list_all(self) -> tuple[Container, ...]:
        rows = self._connection.execute("SELECT * FROM container ORDER BY container_id").fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Container:
        return Container(
            container_id=str(row["container_id"]),
            lifecycle=ContainerLifecycle(str(row["lifecycle"])),
            content_validity=ContainerContentValidity(str(row["content_validity"])),
            active=deserialize_bool(int(row["active"])),
            storage_outcome=(
                None
                if row["storage_outcome"] is None
                else StorageAcceptanceOutcome(str(row["storage_outcome"]))
            ),
            storage_reason=(None if row["storage_reason"] is None else str(row["storage_reason"])),
        )
