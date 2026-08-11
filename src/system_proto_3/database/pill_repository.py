from src.system_proto_3.database.database import Database
from src.system_proto_3.models.pill import PillType


class PillRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @property
    def db(self):
        return self.database.db

    def save(self, *, pill: PillType) -> PillType:
        """Insert the pill type, or update its description if it already exists."""
        pill_type = pill.pill_type.strip()
        if not pill_type:
            raise ValueError("pill_type must not be empty.")

        self.db.execute(
            """INSERT INTO PillType(pill_type, description)
               VALUES (?, ?)
               ON CONFLICT(pill_type)
               DO UPDATE SET description = excluded.description""",
            (pill_type, pill.description.strip()),
        )
        self.db.commit()

        stored = self.get_by_pill_type(pill_type)
        if stored is None:
            raise RuntimeError(f"Failed to retrieve PillType '{pill_type}' after save.")
        return stored

    def get_all(self) -> list[PillType]:
        rows = self.db.execute(
            "SELECT pill_type_id, pill_type, description FROM PillType ORDER BY pill_type"
        ).fetchall()
        return [
            PillType(
                pill_type_id=row["pill_type_id"],
                pill_type=row["pill_type"],
                description=row["description"],
            )
            for row in rows
        ]

    def get_by_pill_type(self, pill_type: str) -> PillType | None:
        row = self.db.execute(
            "SELECT pill_type_id, pill_type, description FROM PillType WHERE pill_type = ?",
            (pill_type,),
        ).fetchone()
        if row is None:
            return None
        return PillType(
            pill_type_id=row["pill_type_id"],
            pill_type=row["pill_type"],
            description=row["description"],
        )
