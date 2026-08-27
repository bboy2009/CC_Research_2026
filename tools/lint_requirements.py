"""Lint the machine-readable requirements registry used by the M6.5 traceability gate."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

REGISTRY = Path("docs/requirements/requirements_registry.csv")
HISTORY = Path("docs/requirements/requirements_history.csv")
FORBIDDEN_DOMAIN_COLOUR = (
    "stored green",
    "stored red",
    "green container state",
    "red container state",
)
NON_TESTABLE = ("where feasible", "where practical")
EXPECTED_MINIMUM_COUNTS = {
    "PRD": 85,
    "SW": 40,
    "UX": 19,
    "NFR": 11,
    "SYS": 9,
    "TERM": 6,
    "PLAN": 3,
    "UI": 19,
    "HW": 5,
    "IF": 4,
    "FW": 1,
}
EXPECTED_MINIMUM_TOTAL = sum(EXPECTED_MINIMUM_COUNTS.values())


def main() -> int:
    with REGISTRY.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    with HISTORY.open("r", encoding="utf-8", newline="") as handle:
        history_rows = list(csv.DictReader(handle))

    errors: list[str] = []
    seen: set[str] = set()
    counts: Counter[str] = Counter()
    for line_number, row in enumerate(rows, start=2):
        requirement_id = (row.get("requirement_id") or "").strip()
        text = (row.get("requirement_text") or "").strip()
        if not requirement_id:
            errors.append(f"line {line_number}: missing requirement_id")
            continue
        if requirement_id in seen:
            errors.append(f"line {line_number}: duplicate requirement_id {requirement_id}")
        seen.add(requirement_id)
        counts[requirement_id.split("-", 1)[0]] += 1
        lowered = text.lower()
        if requirement_id.startswith(("PRD-", "SW-", "SYS-", "NFR-")):
            for phrase in FORBIDDEN_DOMAIN_COLOUR:
                if phrase in lowered:
                    errors.append(
                        f"line {line_number}: {requirement_id} contains forbidden "
                        f"domain-colour phrase {phrase!r}"
                    )
        for phrase in NON_TESTABLE:
            if phrase in lowered:
                errors.append(
                    f"line {line_number}: {requirement_id} contains non-testable phrase {phrase!r}"
                )

    history_keys = {
        (row.get("history_key") or "").strip()
        for row in history_rows
        if (row.get("history_key") or "").strip()
    }
    for line_number, row in enumerate(rows, start=2):
        supersedes = (row.get("supersedes") or "").strip()
        if supersedes and supersedes not in history_keys:
            errors.append(
                f"line {line_number}: supersedes target {supersedes!r} is not present "
                "in requirements_history.csv"
            )
    for line_number, row in enumerate(history_rows, start=2):
        if (row.get("status") or "").strip() != "RETIRED":
            errors.append(
                f"history line {line_number}: retired requirement must have status RETIRED"
            )
        if not (row.get("superseded_by") or "").strip():
            errors.append(f"history line {line_number}: missing superseded_by requirement ID")

    for prefix, expected in EXPECTED_MINIMUM_COUNTS.items():
        actual = counts[prefix]
        if actual < expected:
            errors.append(
                f"requirement family {prefix}- regressed: expected at least "
                f"{expected}, found {actual}"
            )
    if len(rows) < EXPECTED_MINIMUM_TOTAL:
        errors.append(
            f"registry count regressed: expected at least {EXPECTED_MINIMUM_TOTAL}, "
            f"found {len(rows)}"
        )

    if errors:
        print("Requirements lint failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    summary = ", ".join(f"{key}={counts[key]}" for key in sorted(EXPECTED_MINIMUM_COUNTS))
    print(
        f"Requirements lint passed: {len(rows)} active requirements, "
        f"{len(seen)} unique IDs, {len(history_rows)} retired definitions; {summary}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
