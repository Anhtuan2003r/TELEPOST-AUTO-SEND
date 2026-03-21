"""Domain and application exceptions."""


class TeleFlowError(Exception):
    """Base application exception."""


class ValidationError(TeleFlowError):
    """Raised when user input is invalid."""


class AuthorizationError(TeleFlowError):
    """Raised when session validation or permission checks fail."""


class PlanLimitError(TeleFlowError):
    """Raised when a plan limit is exceeded."""


class TelegramClientError(TeleFlowError):
    """Raised when Telegram adapter operations fail."""
