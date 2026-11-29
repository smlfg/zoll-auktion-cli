from __future__ import annotations


class ToolError(Exception):
    exit_code = 1

    def __init__(self, message: str, naechster_schritt: str | None = None, **payload):
        super().__init__(message)
        self.message = message
        self.naechster_schritt = naechster_schritt
        self.payload = payload


class NotFound(ToolError):
    exit_code = 1


class UsageError(ToolError):
    exit_code = 2


class SourceError(ToolError):
    exit_code = 3


class ParseError(ToolError):
    exit_code = 3
