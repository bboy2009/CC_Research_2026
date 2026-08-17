"""Application-layer errors exposed to delivery adapters such as the API."""


class ApplicationError(Exception):
    """Base class for expected application workflow failures."""


class ApplicationValidationError(ApplicationError):
    """Raised when a command violates a domain/application validation rule."""


class ApplicationNotFoundError(ApplicationError):
    """Raised when a requested application resource does not exist."""


class ApplicationConflictError(ApplicationError):
    """Raised when a command conflicts with existing persisted state."""
