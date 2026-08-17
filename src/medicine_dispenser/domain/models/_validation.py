"""Small validation helpers shared by pure domain models."""

from datetime import datetime

from medicine_dispenser.domain.errors import DomainValidationError


def require_non_empty(value: str, field_name: str) -> str:
    """Return a stripped string or raise for an empty value."""

    cleaned = value.strip()
    if not cleaned:
        raise DomainValidationError(f"{field_name} must not be empty.")
    return cleaned


def require_positive(value: int, field_name: str) -> int:
    """Require a strictly positive integer."""

    if value <= 0:
        raise DomainValidationError(f"{field_name} must be greater than zero.")
    return value


def require_timezone_aware(value: datetime, field_name: str) -> datetime:
    """Require an offset-aware datetime."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise DomainValidationError(f"{field_name} must be timezone-aware.")
    return value
