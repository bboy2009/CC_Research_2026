"""Exceptions raised when domain invariants are violated."""


class DomainValidationError(ValueError):
    """Raised when a domain object is created with invalid product data."""


class PlacementInvariantError(DomainValidationError):
    """Raised when carousel compartment placement violates a V3 invariant."""
