"""Version 11: repair superseded active dispense-grouping decisions."""

import sqlite3

VERSION = 11
NAME = "grouping_conflict_repair"


def apply(connection: sqlite3.Connection) -> None:
    """Keep the newest active decision for any overlapping schedule membership.

    Older M6.6 medication-plan writes could leave a prior grouping decision active
    when a newer caregiver grouping choice covered one or more of the same schedules.
    The newest decision is the authoritative replacement because medication-plan
    grouping IDs are allocated monotonically with ``next_id()``.
    """

    rows = connection.execute(
        """
        SELECT grouping_decision_id
        FROM dispense_grouping_decision
        WHERE active = 1
        ORDER BY grouping_decision_id DESC
        """
    ).fetchall()

    claimed_schedule_ids: set[int] = set()
    deactivate_ids: list[int] = []

    for row in rows:
        decision_id = int(row["grouping_decision_id"])
        member_rows = connection.execute(
            """
            SELECT schedule_id
            FROM dispense_grouping_member
            WHERE grouping_decision_id = ?
            ORDER BY schedule_id
            """,
            (decision_id,),
        ).fetchall()
        members = {int(member["schedule_id"]) for member in member_rows}
        if claimed_schedule_ids.intersection(members):
            deactivate_ids.append(decision_id)
            continue
        claimed_schedule_ids.update(members)

    if deactivate_ids:
        connection.executemany(
            "UPDATE dispense_grouping_decision SET active = 0 WHERE grouping_decision_id = ?",
            ((decision_id,) for decision_id in deactivate_ids),
        )
