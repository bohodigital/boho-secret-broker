"""Stable public errors shared by client and receiver."""

from __future__ import annotations


class BrokerError(RuntimeError):
    """A sanitized failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code

class ClientError(RuntimeError):
    """A client failure that is safe to display."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
