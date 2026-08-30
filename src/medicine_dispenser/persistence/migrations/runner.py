"""Small deterministic SQLite migration runner."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from medicine_dispenser.persistence.migrations.versions import (
    v001_initial_schema,
    v002_semantic_terminology,
    v003_architecture_alignment,
    v004_m65_current_baseline,
    v005_pre_gate_confirmation,
    v006_container_state_alignment,
    v007_confirmation_evidence_alignment,
    v008_provenance_default_correction,
    v009_medication_prescription_editing,
    v010_m66_preparation_planning,
    v011_grouping_conflict_repair,
)


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    apply: Callable[[sqlite3.Connection], None]


MIGRATIONS: tuple[Migration, ...] = (
    Migration(
        version=v001_initial_schema.VERSION,
        name=v001_initial_schema.NAME,
        apply=v001_initial_schema.apply,
    ),
    Migration(
        version=v002_semantic_terminology.VERSION,
        name=v002_semantic_terminology.NAME,
        apply=v002_semantic_terminology.apply,
    ),
    Migration(
        version=v003_architecture_alignment.VERSION,
        name=v003_architecture_alignment.NAME,
        apply=v003_architecture_alignment.apply,
    ),
    Migration(
        version=v004_m65_current_baseline.VERSION,
        name=v004_m65_current_baseline.NAME,
        apply=v004_m65_current_baseline.apply,
    ),
    Migration(
        version=v005_pre_gate_confirmation.VERSION,
        name=v005_pre_gate_confirmation.NAME,
        apply=v005_pre_gate_confirmation.apply,
    ),
    Migration(
        version=v006_container_state_alignment.VERSION,
        name=v006_container_state_alignment.NAME,
        apply=v006_container_state_alignment.apply,
    ),
    Migration(
        version=v007_confirmation_evidence_alignment.VERSION,
        name=v007_confirmation_evidence_alignment.NAME,
        apply=v007_confirmation_evidence_alignment.apply,
    ),
    Migration(
        version=v008_provenance_default_correction.VERSION,
        name=v008_provenance_default_correction.NAME,
        apply=v008_provenance_default_correction.apply,
    ),
    Migration(
        version=v009_medication_prescription_editing.VERSION,
        name=v009_medication_prescription_editing.NAME,
        apply=v009_medication_prescription_editing.apply,
    ),
    Migration(
        version=v010_m66_preparation_planning.VERSION,
        name=v010_m66_preparation_planning.NAME,
        apply=v010_m66_preparation_planning.apply,
    ),
    Migration(
        version=v011_grouping_conflict_repair.VERSION,
        name=v011_grouping_conflict_repair.NAME,
        apply=v011_grouping_conflict_repair.apply,
    ),
)


def _ensure_version_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )


def current_schema_version(connection: sqlite3.Connection) -> int:
    """Return the highest successfully applied migration version."""

    _ensure_version_table(connection)
    row = connection.execute(
        "SELECT COALESCE(MAX(version), 0) AS version FROM schema_version"
    ).fetchone()
    if row is None:
        return 0
    return int(row["version"])


def run_migrations(connection: sqlite3.Connection) -> int:
    """Apply all pending migrations in ascending version order."""

    _ensure_version_table(connection)
    connection.commit()

    try:
        # Acquire the write lock before checking the current version so two startup
        # processes cannot both decide that the same migration is pending.
        connection.execute("BEGIN IMMEDIATE")
        applied_version = current_schema_version(connection)

        for migration in MIGRATIONS:
            if migration.version <= applied_version:
                continue

            migration.apply(connection)
            connection.execute(
                "INSERT INTO schema_version(version, name, applied_at) VALUES (?, ?, ?)",
                (migration.version, migration.name, datetime.now(UTC).isoformat()),
            )
            applied_version = migration.version

        connection.commit()
        return applied_version
    except Exception:
        connection.rollback()
        raise
