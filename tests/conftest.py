"""Shared pytest fixtures for Disha — Career GPS tests."""

from __future__ import annotations

import pytest

from app.data import load_routes
from app.schemas import Assessment, BudgetBand, RouteData


@pytest.fixture(autouse=True)
def _isolate_api_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


@pytest.fixture(scope="session")
def catalog_routes() -> tuple[RouteData, ...]:
    return load_routes()


@pytest.fixture
def tech_assessment() -> Assessment:
    return Assessment(
        answers=[5, 5, 2, 2, 3, 4, 5, 2, 2, 3],
        budget=BudgetBand.HIGH,
        years_before_earning=7,
        willing_to_relocate=True,
        name="Aarav",
    )


@pytest.fixture
def balanced_assessment() -> Assessment:
    return Assessment(
        answers=[4, 4, 4, 4, 4, 4, 4, 4, 4, 4],
        budget=BudgetBand.HIGH,
        years_before_earning=7,
        willing_to_relocate=True,
    )
