class ApiError(Exception):
    """An error that should be shown to the caller with a given HTTP status."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


class RuleViolation(ApiError):
    """A business rule refused the request (deadline passed, no seats, already registered...)."""

    def __init__(self, message):
        super().__init__(message, 409)
