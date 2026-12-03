"""FastAPI application factory and static-asset configuration for Disha — Career GPS."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from app.api.routes import router as api_router
from app.config import (
    GZIP_MINIMUM_SIZE_BYTES,
    MAX_REQUEST_BODY_BYTES,
    PUBLIC_DIR,
    STATIC_CACHE_CONTROL,
)
from app.ratelimit import RateLimitMiddleware, SlidingWindowRateLimiter
from app.security import BodySizeLimitMiddleware, SecurityHeadersMiddleware


class CachedStaticFiles(StaticFiles):
    """StaticFiles mount that attaches Cache-Control headers to served assets."""

    def __init__(
        self,
        *args: Any,
        cache_control: str = STATIC_CACHE_CONTROL,
        **kwargs: Any,
    ) -> None:
        """Initialise static files handler with an explicit Cache-Control header."""
        super().__init__(*args, **kwargs)
        self._cache_control = cache_control

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Serve static asset and attach Cache-Control on successful responses."""
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = self._cache_control
        return response


def create_app(
    public_dir: Path = PUBLIC_DIR,
    rate_limiter: SlidingWindowRateLimiter | None = None,
) -> FastAPI:
    """Construct and configure the Disha FastAPI application.

    Middleware order (outermost to innermost):
    SecurityHeadersMiddleware -> RateLimitMiddleware -> BodySizeLimitMiddleware -> GZipMiddleware.
    No CORS middleware is registered so browser access remains same-origin only.

    Args:
        public_dir: Directory containing static frontend assets.
        rate_limiter: Optional SlidingWindowRateLimiter instance (useful in tests).

    Returns:
        Configured FastAPI application instance.
    """
    application = FastAPI(
        title="Disha — Career GPS",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    application.include_router(api_router)

    if public_dir.is_dir():
        application.mount(
            "/",
            CachedStaticFiles(directory=public_dir, html=True),
            name="static",
        )

    # Starlette wraps middlewares in reverse registration order (last added runs first).
    application.add_middleware(GZipMiddleware, minimum_size=GZIP_MINIMUM_SIZE_BYTES)
    application.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)
    application.add_middleware(RateLimitMiddleware, limiter=rate_limiter)
    application.add_middleware(SecurityHeadersMiddleware)
    return application


app: FastAPI = create_app()
