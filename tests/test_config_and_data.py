from __future__ import annotations

import pytest

from app.config import DEFAULT_GEMINI_MODEL, get_gemini_api_key, get_gemini_model
from app.schemas import CareerBlock, RouteData


def test_routes_catalog_has_six_telangana_routes(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    expected_ids = {
        "mpc-btech-cse",
        "polytechnic-ecet",
        "bipc-health",
        "mec-commerce-ca",
        "design-bdes",
        "iti-apprentice",
    }
    assert len(catalog_routes) == 6
    assert {route.id for route in catalog_routes} == expected_ids


def test_every_route_covers_all_five_career_os_blocks(
    catalog_routes: tuple[RouteData, ...],
) -> None:
    expected_blocks = set(CareerBlock)
    for route in catalog_routes:
        route_blocks = {milestone.block for milestone in route.milestones}
        assert route_blocks == expected_blocks, f"{route.id} missing blocks"
        for milestone in route.milestones:
            assert len(milestone.task_templates) >= 5


def test_env_config_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert get_gemini_api_key() == ""
    assert get_gemini_model() == DEFAULT_GEMINI_MODEL

    monkeypatch.setenv("GEMINI_API_KEY", "  test-key-123  ")
    monkeypatch.setenv("GEMINI_MODEL", "  gemini-2.5-pro  ")
    assert get_gemini_api_key() == "test-key-123"
    assert get_gemini_model() == "gemini-2.5-pro"

    monkeypatch.setenv("GEMINI_MODEL", "   ")
    assert get_gemini_model() == DEFAULT_GEMINI_MODEL
