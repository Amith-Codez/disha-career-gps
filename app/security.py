"""Security utilities, input sanitisation, and HTTP protection middleware."""

from __future__ import annotations

import json
import re

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import MAX_REQUEST_BODY_BYTES, SECURITY_HEADERS

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<[^>]*>")
_WHITESPACE_RE = re.compile(r"\s+")


class _BodyTooLargeError(Exception):
    """Internal signal raised when a streamed HTTP body exceeds the size limit."""


def sanitise_text(value: str) -> str:
    """Strip HTML tags, control characters, and excess whitespace from untrusted text.

    Args:
        value: Raw user-supplied string.

    Returns:
        Cleaned single-line string safe for engine processing and prompt inclusion.
    """
    cleaned = _HTML_TAG_RE.sub(" ", value)
    cleaned = _CONTROL_CHAR_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned)
    return cleaned.strip()


def sanitise_prompt_input(value: str | None, max_length: int) -> str:
    """Sanitise, remove stray angle brackets, and cap length for LLM prompts.

    Args:
        value: Optional untrusted user text.
        max_length: Maximum permitted character count after cleaning.

    Returns:
        Bounded clean string safe to place inside prompt delimiter tags.
    """
    if not value:
        return ""
    cleaned = sanitise_text(value).replace("<", " ").replace(">", " ")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned[:max_length].strip()


def wrap_student_note(value: str | None, max_length: int) -> str:
    """Wrap sanitised untrusted student text inside `<student_note>` tags.

    Args:
        value: Optional untrusted student text (e.g., name or note).
        max_length: Maximum permitted character count for the note content.

    Returns:
        Delimited `<student_note>...</student_note>` string.
    """
    safe_value = sanitise_prompt_input(value, max_length)
    return f"<student_note>{safe_value}</student_note>"


async def _send_json_error(send: Send, status_code: int, detail: str) -> None:
    """Send a minimal JSON error response directly over ASGI."""
    body = json.dumps({"detail": detail}).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class SecurityHeadersMiddleware:
    """ASGI middleware attaching strict CSP and defensive HTTP headers."""

    def __init__(self, app: ASGIApp) -> None:
        """Initialise middleware wrapping the next ASGI application."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Attach configured security headers to every HTTP response."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for key, value in SECURITY_HEADERS.items():
                    headers.setdefault(key, value)
            await send(message)

        await self.app(scope, receive, send_with_headers)


def _check_declared_content_length(scope: Scope, max_bytes: int) -> tuple[int, str] | None:
    """Validate Content-Length header against max_bytes if present."""
    content_length = Headers(scope=scope).get("content-length")
    if content_length is None:
        return None
    try:
        declared_size = int(content_length)
    except ValueError:
        return (400, "Invalid Content-Length header.")
    if declared_size < 0:
        return (400, "Invalid Content-Length header.")
    if declared_size > max_bytes:
        return (413, "Request body too large.")
    return None


class BodySizeLimitMiddleware:
    """ASGI middleware rejecting HTTP request bodies exceeding a byte limit."""

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_REQUEST_BODY_BYTES) -> None:
        """Initialise middleware with an explicit maximum request body size."""
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Enforce body size limits via Content-Length and streamed chunk counting."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        error = _check_declared_content_length(scope, self.max_bytes)
        if error is not None:
            await _send_json_error(send, error[0], error[1])
            return

        received_bytes = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > self.max_bytes:
                    raise _BodyTooLargeError
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLargeError:
            if not response_started:
                await _send_json_error(send, 413, "Request body too large.")
