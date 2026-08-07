from src.system_proto_2.models.pill import PillType
from src.system_proto_2.database.database import Database


class PillRepository:
    """
    Repository for PillType.
    """


    def __init__(self, database: Database):
        self.database = database


    @property
    def db(self):
        """
        Returns the active database connection.
        """
        if self.database.db is None:
            raise RuntimeError("Database is not established.")

        return self.database.db


    def insert(self, *, pill: PillType) -> PillType:

        self.db.execute(
            """INSERT OR IGNORE INTO PillType
            (code, description) VALUES (?, ?)""",
            (pill.code, pill.description),
        )

        self.db.commit()
        stored_pill = self.get_by_code(pill.code)

        if stored_pill is None:
            raise RuntimeError(f"Failed to retrieve PillType '{pill.code}' after insert.")

        return stored_pill


    def get_all(self) -> list[PillType]:

        cursor = self.db.execute(
            """SELECT pill_type_id, code,description FROM PillType ORDER BY code"""
        )

        pill_types = []

        for row in cursor.fetchall():
            pill_types.append(
                PillType(
                    pill_type_id=row["pill_type_id"],
                    code=row["code"],
                    description=row["description"],
                )
            )

        return pill_types


    def get_by_code(self, code: str) -> PillType | None:

        cursor = self.db.execute("""SELECT * FROM PillType WHERE code = ?""", (code,))
        row = cursor.fetchone()

        if row is None:
            return None
        else: 
            return PillType(
            pill_type_id=row["pill_type_id"],
            code=row["code"],
            description=row["description"],
        )