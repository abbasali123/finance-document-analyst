class FinanceError(Exception):
    """Base class for domain errors (mapped to HTTP codes by the API)."""


class ValidationError(FinanceError):
    pass


class NotFoundError(FinanceError):
    pass


class ConflictError(FinanceError):
    pass
