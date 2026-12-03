from __future__ import annotations

import asyncio
from typing import Any

import pytest
from starlette.types import Message, Scope

from app.ratelimit import RateLimitMiddleware, SlidingWindowRateLimiter
from app.security import (
    BodySizeLimitMiddleware,
    SecurityHeadersMiddleware,
    sanitise_prompt_input,
    sanitise_text,
    wrap_student_note,
)


def test_sanitiser_helpers() -> None:
    assert sanitise_text("<b>Hi</b>\x00\tthere") == "Hi there"
    assert sanitise_prompt_input(None, 20) == ""
    assert sanitise_prompt_input("<i>Hello</i> <bad", 10) == "Hello bad"
    assert sanitise_prompt_input("abcdef", 4) == "abcd"
    assert wrap_student_note("  <em>Riya</em>  ", 10) == "<student_note>Riya</student_note>"
    assert wrap_student_note(None, 10) == "<student_note></student_note>"


def test_sliding_window_rate_limiter_validation_and_window() -> None:
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(max_requests=0, window_seconds=60)
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(max_requests=5, window_seconds=0)

    now = 10.0
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=30, clock=lambda: now)

    assert limiter.is_allowed("1.2.3.4") == (True, 0)
    assert limiter.is_allowed("1.2.3.4") == (True, 0)
    allowed, retry_after = limiter.is_allowed("1.2.3.4")
    assert allowed is False
    assert retry_after == 30

    # Other IP has independent quota
    assert limiter.is_allowed("5.6.7.8") == (True, 0)

    # Advance past window
    now += 31.0
    assert limiter.is_allowed("1.2.3.4") == (True, 0)
    limiter.reset()
    assert limiter.is_allowed("1.2.3.4") == (True, 0)


def test_middlewares_pass_through_non_http_scopes() -> None:
    called: list[str] = []

    async def dummy_app(scope: Scope, receive: Any, send: Any) -> None:
        called.append(scope["type"])

    async def noop_receive() -> Message:
        return {"type": "lifespan.startup"}

    async def noop_send(_message: Message) -> None:
        return None

    scope: Scope = {"type": "lifespan"}
    for middleware in (
        SecurityHeadersMiddleware(dummy_app),
        BodySizeLimitMiddleware(dummy_app, max_bytes=10),
        RateLimitMiddleware(dummy_app),
    ):
        asyncio.run(middleware(scope, noop_receive, noop_send))

    assert called == ["lifespan", "lifespan", "lifespan"]


def test_body_size_limit_middleware_rejects_invalid_and_chunked_oversize() -> None:
    async def ok_app(scope: Scope, receive: Any, send: Any) -> None:
        while True:
            msg = await receive()
            if not msg.get("more_body", False):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = BodySizeLimitMiddleware(ok_app, max_bytes=10)

    async def run_request(headers: list[tuple[bytes, bytes]], chunks: list[bytes]) -> int:
        idx = 0
        sent: list[Message] = []

        async def receive() -> Message:
            nonlocal idx
            chunk = chunks[idx] if idx < len(chunks) else b""
            idx += 1
            return {
                "type": "http.request",
                "body": chunk,
                "more_body": idx < len(chunks),
            }

        async def send(message: Message) -> None:
            sent.append(message)

        scope: Scope = {"type": "http", "path": "/api/test", "headers": headers}
        await middleware(scope, receive, send)
        return int(sent[0]["status"])

    assert asyncio.run(run_request([(b"content-length", b"abc")], [b""])) == 400
    assert asyncio.run(run_request([(b"content-length", b"-5")], [b""])) == 400
    assert asyncio.run(run_request([(b"content-length", b"11")], [b"x" * 11])) == 413
    # Chunked request without Content-Length exceeding max_bytes
    assert asyncio.run(run_request([], [b"123456", b"78901"])) == 413
    # Small request succeeds
    assert asyncio.run(run_request([(b"content-length", b"5")], [b"12345"])) == 200
