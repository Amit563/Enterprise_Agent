class LlmError(Exception):
    """Base safe provider error."""


class LlmDisabledError(LlmError):
    pass


class LlmUnavailableError(LlmError):
    pass


class LlmModelMissingError(LlmError):
    pass


class LlmTimeoutError(LlmError):
    pass


class LlmBusyError(LlmError):
    pass


class LlmRateLimitError(LlmError):
    pass