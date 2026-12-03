"""Sliding-window per-IP rate limiter and ASGI middleware."""

from __future__ import annotations

import json
import math
import time
from collections import deque
from collections.abc import Callable

from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import API_PREFIX, RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS


class SlidingWindowRateLimiter:
    """In-memory sliding-window per-IP request rate limiter."""

    def __init__(
        self,
        max_requests: int = RATE_LIMIT_REQUESTS,
        window_seconds: int = RATE_LIMIT_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Initialise limiter with request budget, window duration, and clock.

        Args:
            max_requests: Maximum requests permitted per IP within one window.
            window_seconds: Sliding window size in seconds.
            clock: Monotonic timestamp provider (injectable for deterministic tests).
        """
        if max_requests < 1:
            msg = f"max_requests must be at least 1, got {max_requests}."
            raise ValueError(msg)
        if window_seconds < 1:
            msg = f"window_seconds must be at least 1, got {window_seconds}."
            raise ValueError(msg)

        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._buckets: dict[str, deque[float]] = {}

    def is_allowed(self, client_ip: str) -> tuple[bool, int]:
        """Check and record whether a request from client_ip is allowed.

        Args:
            client_ip: Identifier for the calling client IP address.

        Returns:
            Tuple of (allowed, retry_after_seconds). retry_after_seconds is 0 when allowed.
        """
        now = self._clock()
        cutoff = now - self.window_seconds
        bucket = self._buckets.setdefault(client_ip, deque())

        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
            return (False, retry_after)

        bucket.append(now)
        return (True, 0)

    def reset(self) -> None:
        """Clear all tracked client request timestamps."""
        self._buckets.clear()


def _extract_client_ip(scope: Scope) -> str:
    """Extract client host string from ASGI scope safely."""
    client = scope.get("client")
    if isinstance(client, (tuple, list)) and client:
        host = client[0]
        if isinstance(host, str) and host:
            return host
    return "unknown"


async def _send_rate_limited(send: Send, retry_after: int) -> None:
    """Send an HTTP 429 Too Many Requests JSON response."""
    body = json.dumps({"detail": "Too many requests. Please try again shortly."}).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"retry-after", str(retry_after).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class RateLimitMiddleware:
    """ASGI middleware applying per-IP sliding-window rate limits to /api/* routes."""

    def __init__(
        self,
        app: ASGIApp,
        limiter: SlidingWindowRateLimiter | None = None,
        path_prefix: str = API_PREFIX,
    ) -> None:
        """Initialise middleware with a rate limiter instance and protected path prefix."""
        self.app = app
        self.limiter = limiter if limiter is not None else SlidingWindowRateLimiter()
        self.path_prefix = path_prefix

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Enforce rate limiting on HTTP requests matching the API path prefix."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        if path == self.path_prefix or path.startswith(f"{self.path_prefix}/"):
            client_ip = _extract_client_ip(scope)
            allowed, retry_after = self.limiter.is_allowed(client_ip)
            if not allowed:
                await _send_rate_limited(send, retry_after)
                return

        await self.app(scope, receive, send)
