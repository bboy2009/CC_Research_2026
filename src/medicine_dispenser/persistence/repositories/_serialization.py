"""SQLite serialization helpers for domain scalar types."""

import json
from datetime import date, datetime, time


def serialize_bool(value: bool) -> int:
    return 1 if value else 0


def deserialize_bool(value: int) -> bool:
    return bool(value)


def serialize_datetime(value: datetime) -> str:
    return value.isoformat()


def deserialize_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def serialize_date(value: date) -> str:
    return value.isoformat()


def deserialize_date(value: str) -> date:
    return date.fromisoformat(value)


def serialize_time(value: time) -> str:
    return value.isoformat()


def deserialize_time(value: str) -> time:
    return time.fromisoformat(value)


def serialize_details(value: dict[str, str]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def deserialize_details(value: str) -> dict[str, str]:
    decoded = json.loads(value)
    if not isinstance(decoded, dict):
        raise ValueError("system_event details_json must decode to an object")
    return {str(key): str(item) for key, item in decoded.items()}
