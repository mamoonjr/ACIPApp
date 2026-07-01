"""Domain exceptions for consistent error handling across modules."""


class AcipError(Exception):
    """Base exception for all ACIP domain and application errors."""

    def __init__(self, message: str, code: str = "ACIP_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class NotFoundError(AcipError):
    """Raised when a requested entity does not exist."""

    def __init__(self, entity: str, identifier: object) -> None:
        super().__init__(f"{entity} not found: {identifier}", code="NOT_FOUND")


class ValidationError(AcipError):
    """Raised when domain validation fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="VALIDATION_ERROR")


class ConfigurationError(AcipError):
    """Raised when required configuration is missing or invalid."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="CONFIGURATION_ERROR")


class AuthenticationError(AcipError):
    """Raised when authentication or authorization fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="AUTHENTICATION_ERROR")


class AuthorizationError(AcipError):
    """Raised when the user lacks required permissions."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="FORBIDDEN")
