"""Curated Telangana post-Class-10 route catalog loader."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.config import ROUTES_DATA_PATH
from app.schemas import RouteData, RoutesCatalog


@lru_cache(maxsize=4)
def load_routes(path: Path = ROUTES_DATA_PATH) -> tuple[RouteData, ...]:
    """Load and validate curated routes from JSON.

    Args:
        path: Path to the routes JSON knowledge base file.

    Returns:
        Immutable tuple of validated RouteData entries.
    """
    raw_text = path.read_text(encoding="utf-8")
    catalog = RoutesCatalog.model_validate(json.loads(raw_text))
    return tuple(catalog.routes)
