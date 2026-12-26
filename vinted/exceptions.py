"""Public exceptions. Error messages never contain response bodies or credentials."""


class VintedError(Exception):
    """Base class for failures reported by the client."""


class InvalidUrlException(VintedError, ValueError):
    """An ID or URL cannot identify a resource on the selected marketplace."""


class InvalidResponseError(VintedError):
    """The service did not return recognizable data."""

    def __init__(self, message: str, *, reason: str = "response"):
        super().__init__(message)
        self.reason = reason


class TransportError(VintedError):
    """The HTTP request could not be completed."""


class HTTPError(VintedError):
    """An HTTP failure with a public operation label and retry delay in seconds."""

    def __init__(
        self, message: str, *, status: int = 0, retry_after: int = 0, operation: str = "request"
    ):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after
        self.operation = operation


class RateLimitExceededException(HTTPError):
    """The marketplace returned HTTP 429."""
