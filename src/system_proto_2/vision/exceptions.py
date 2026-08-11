"""
Vision subsystem exceptions.
"""


class VisionError(Exception):
    """
    Base exception for the Vision subsystem.
    """
    pass


class VisionRequestError(VisionError):
    """
    Raised when a Vision request cannot be sent.
    """
    pass


class VisionResponseError(VisionError):
    """
    Raised when the Vision engine returns an
    invalid or incomplete response.
    """
    pass


class VisionConfigurationError(VisionError):
    """
    Raised when the Vision subsystem has been
    configured incorrectly.
    """
    pass