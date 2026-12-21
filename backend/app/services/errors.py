"""Domain errors raised by services and mapped to HTTP codes in main.py.

NotFound -> 404, Validation -> 422, Conflict -> 409.
"""


class ServiceNotFoundError(LookupError):
    pass


class ServiceValidationError(ValueError):
    pass


class ServiceConflictError(RuntimeError):
    pass


class SubjectConflictError(ServiceValidationError):
    """An external record already belongs to another subject."""
