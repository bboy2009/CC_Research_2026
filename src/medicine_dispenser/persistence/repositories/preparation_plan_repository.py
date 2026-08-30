"""SQLite persistence for ContainerPreparationPlan and its confirmed items."""

import sqlite3

from medicine_dispenser.domain.models import (
    ContainerPreparationItem,
    ContainerPreparationPlan,
)
from medicine_dispenser.persistence.repositories._serialization import deserialize_datetime


class PreparationPlanRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, plan: ContainerPreparationPlan) -> None:
        self._connection.execute(
            """
            INSERT INTO container_preparation_plan(
                preparation_id, event_key, due_at, container_id, active
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(preparation_id) DO UPDATE SET
                event_key = excluded.event_key,
                due_at = excluded.due_at,
                container_id = excluded.container_id,
                active = excluded.active
            """,
            (
                plan.preparation_id,
                plan.event_key,
                plan.due_at.isoformat(),
                plan.container_id,
                int(plan.active),
            ),
        )

    def get(self, preparation_id: int) -> ContainerPreparationPlan | None:
        row = self._connection.execute(
            "SELECT * FROM container_preparation_plan WHERE preparation_id = ?",
            (preparation_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def get_by_event_key(self, event_key: str) -> ContainerPreparationPlan | None:
        row = self._connection.execute(
            "SELECT * FROM container_preparation_plan WHERE event_key = ?",
            (event_key,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def get_by_container(self, container_id: str) -> ContainerPreparationPlan | None:
        row = self._connection.execute(
            """
            SELECT * FROM container_preparation_plan
            WHERE container_id = ? AND active = 1
            ORDER BY due_at, preparation_id
            LIMIT 1
            """,
            (container_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(preparation_id), 0) + 1 AS next_id FROM container_preparation_plan"
        ).fetchone()
        return int(row["next_id"])

    def list_all(self) -> tuple[ContainerPreparationPlan, ...]:
        rows = self._connection.execute(
            "SELECT * FROM container_preparation_plan ORDER BY due_at, preparation_id"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def replace_items(
        self,
        preparation_id: int,
        items: tuple[ContainerPreparationItem, ...],
    ) -> None:
        self._connection.execute(
            "DELETE FROM container_preparation_item WHERE preparation_id = ?",
            (preparation_id,),
        )
        for item in items:
            self._connection.execute(
                """
                INSERT INTO container_preparation_item(
                    preparation_id, medication_id, quantity
                ) VALUES (?, ?, ?)
                """,
                (item.preparation_id, item.medication_id, item.quantity),
            )

    def list_items(self, preparation_id: int) -> tuple[ContainerPreparationItem, ...]:
        rows = self._connection.execute(
            """
            SELECT preparation_id, medication_id, quantity
            FROM container_preparation_item
            WHERE preparation_id = ?
            ORDER BY medication_id
            """,
            (preparation_id,),
        ).fetchall()
        return tuple(
            ContainerPreparationItem(
                preparation_id=int(row["preparation_id"]),
                medication_id=int(row["medication_id"]),
                quantity=int(row["quantity"]),
            )
            for row in rows
        )

    @staticmethod
    def _from_row(row: sqlite3.Row) -> ContainerPreparationPlan:
        return ContainerPreparationPlan(
            preparation_id=int(row["preparation_id"]),
            event_key=str(row["event_key"]),
            due_at=deserialize_datetime(str(row["due_at"])),
            container_id=(None if row["container_id"] is None else str(row["container_id"])),
            active=bool(row["active"]),
        )
