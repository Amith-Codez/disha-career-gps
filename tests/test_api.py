from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.ai import gemini
from app.config import MAX_REQUEST_BODY_BYTES, SECURITY_HEADERS
from app.data import load_routes
from app.engine.ranking import rank_routes
from app.main import create_app
from app.ratelimit import SlidingWindowRateLimiter
from app.schemas import Assessment


def _valid_assessment() -> dict[str, Any]:
    return {
        "answers": [5, 5, 2, 2, 3, 4, 5, 2, 2, 3],
        "budget": "high",
        "years_before_earning": 7,
        "willing_to_relocate": True,
        "name": "Aarav",
    }


def _assert_security_headers(headers: Any) -> None:
    for key, value in SECURITY_HEADERS.items():
        assert headers.get(key) == value
    assert "access-control-allow-origin" not in {k.lower() for k in headers}


def test_health_endpoint_fallback_and_gemini_modes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = TestClient(create_app())

    res_fallback = client.get("/api/health")
    assert res_fallback.status_code == 200
    assert res_fallback.json() == {"status": "ok", "ai": "fallback"}
    _assert_security_headers(res_fallback.headers)

    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    res_gemini = client.get("/api/health")
    assert res_gemini.status_code == 200
    assert res_gemini.json() == {"status": "ok", "ai": "gemini"}
    _assert_security_headers(res_gemini.headers)


def test_post_routes_offline_and_mocked_gemini(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gemini.clear_ai_cache()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = TestClient(create_app())

    res = client.post("/api/routes", json=_valid_assessment())
    assert res.status_code == 200
    data = res.json()
    expected_ranked = rank_routes(Assessment(**_valid_assessment()), load_routes())
    assert len(data) == 3
    assert [item["facts"]["id"] for item in data] == [r.route.id for r in expected_ranked]
    assert [item["fit"] for item in data] == [r.fit for r in expected_ranked]
    _assert_security_headers(res.headers)

    # Now with mocked Gemini client
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

    class FakeModels:
        async def generate_content(self, **_kwargs: Any) -> Any:
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "why": "Tailored reason from Gemini.",
                        "risk": "Honest risk from Gemini.",
                    }
                )
            )

    monkeypatch.setattr(
        gemini.genai,
        "Client",
        lambda api_key: SimpleNamespace(aio=SimpleNamespace(models=FakeModels())),
    )

    res_ai = client.post("/api/routes", json=_valid_assessment())
    assert res_ai.status_code == 200
    ai_data = res_ai.json()
    assert ai_data[0]["why"] == "Tailored reason from Gemini."
    assert ai_data[0]["risk"] == "Honest risk from Gemini."
    assert ai_data[0]["fit"] == data[0]["fit"]


def test_post_plan_success_and_404() -> None:
    client = TestClient(create_app())

    ok = client.post(
        "/api/plan",
        json={"route_id": "polytechnic-ecet", "start_date": "2026-06-01"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["route_id"] == "polytechnic-ecet"
    assert body["start_date"] == "2026-06-01"
    assert len(body["milestones"]) >= 5

    missing = client.post(
        "/api/plan",
        json={"route_id": "nonexistent-route", "start_date": "2026-06-01"},
    )
    assert missing.status_code == 404
    _assert_security_headers(missing.headers)


def test_post_week_fallback_mocked_and_404(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gemini.clear_ai_cache()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = TestClient(create_app())

    payload = {
        "assessment": _valid_assessment(),
        "route_id": "mpc-btech-cse",
        "milestone_id": "mpc-inter-1",
        "hours_per_week": 12,
        "load_factor": 1.0,
    }
    res = client.post("/api/week", json=payload)
    assert res.status_code == 200
    week = res.json()
    assert week["effective_hours"] == 12.0
    assert 3 <= len(week["tasks"]) <= 5

    # Mocked Gemini success for /api/week
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

    class FakeWeekModels:
        async def generate_content(self, **_kwargs: Any) -> Any:
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "tasks": [
                            {
                                "title": "Solve EAPCET Algebra Drills",
                                "detail": "Complete 25 problems and check solutions.",
                                "minutes": 90,
                            },
                            {
                                "title": "Build Python Console Script",
                                "detail": "Practice loops and functions for 1 hour.",
                                "minutes": 60,
                            },
                            {
                                "title": "Review Physics Formulas",
                                "detail": "Summarise kinematics laws on flashcards.",
                                "minutes": 45,
                            },
                        ]
                    }
                )
            )

    monkeypatch.setattr(
        gemini.genai,
        "Client",
        lambda api_key: SimpleNamespace(aio=SimpleNamespace(models=FakeWeekModels())),
    )
    res_ai = client.post("/api/week", json=payload)
    assert res_ai.status_code == 200
    week_ai = res_ai.json()
    assert week_ai["effective_hours"] == 12.0
    assert len(week_ai["tasks"]) == 3
    assert week_ai["tasks"][0]["title"] == "Solve EAPCET Algebra Drills"

    bad_route = client.post("/api/week", json={**payload, "route_id": "unknown"})
    assert bad_route.status_code == 404

    bad_milestone = client.post("/api/week", json={**payload, "milestone_id": "unknown"})
    assert bad_milestone.status_code == 404


def test_post_checkin_success_and_404() -> None:
    client = TestClient(create_app())

    payload = {
        "assessment": {
            "answers": [4, 4, 5, 3, 4, 3, 4, 5, 2, 3],
            "budget": "high",
            "years_before_earning": 7,
            "willing_to_relocate": True,
        },
        "route_id": "mpc-btech-cse",
        "completed": 2,
        "total": 4,
        "note": "I now love design and drawing",
        "history": [{"completed": 3, "total": 4}],
        "current_load_factor": 1.0,
    }
    res = client.post("/api/checkin", json=payload)
    assert res.status_code == 200
    body = res.json()
    assert body["completion_rate"] == 0.5
    assert body["proposal"] is not None
    assert body["proposal"]["target_route_id"] == "design-bdes"

    bad_route = client.post("/api/checkin", json={**payload, "route_id": "unknown"})
    assert bad_route.status_code == 404


@pytest.mark.parametrize(
    ("endpoint", "bad_body"),
    [
        ("/api/routes", {"answers": [3] * 9, "budget": "low", "years_before_earning": 4}),
        ("/api/routes", {**_valid_assessment(), "extra": "nope"}),
        ("/api/plan", {"route_id": "mpc-btech-cse", "start_date": "not-a-date"}),
        (
            "/api/week",
            {
                "assessment": _valid_assessment(),
                "route_id": "mpc-btech-cse",
                "milestone_id": "mpc-inter-1",
                "hours_per_week": 100,
            },
        ),
        (
            "/api/checkin",
            {
                "assessment": _valid_assessment(),
                "route_id": "mpc-btech-cse",
                "completed": 5,
                "total": 3,
            },
        ),
    ],
)
def test_endpoints_return_422_on_invalid_input(
    endpoint: str,
    bad_body: dict[str, Any],
) -> None:
    client = TestClient(create_app())
    res = client.post(endpoint, json=bad_body)
    assert res.status_code == 422
    _assert_security_headers(res.headers)


def test_rate_limit_returns_429_with_headers() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60)
    client = TestClient(create_app(rate_limiter=limiter))

    for _ in range(3):
        ok = client.get("/api/health")
        assert ok.status_code == 200

    blocked = client.get("/api/health")
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    _assert_security_headers(blocked.headers)


def test_request_body_size_limit_returns_413() -> None:
    client = TestClient(create_app())
    oversized = {"answers": [3] * 10, "name": "A" * (MAX_REQUEST_BODY_BYTES + 100)}
    res = client.post("/api/routes", json=oversized)
    assert res.status_code == 413
    _assert_security_headers(res.headers)


def test_static_mount_serves_with_cache_headers_and_gzip(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<!doctype html><html><body>Disha</body></html>")
    (tmp_path / "app.js").write_text("// " + ("console.log('disha');\n" * 60))

    limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=60)
    client = TestClient(create_app(public_dir=tmp_path, rate_limiter=limiter))

    # Exhaust API rate limit first; static files should remain unaffected
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health").status_code == 429

    res_html = client.get("/")
    assert res_html.status_code == 200
    assert "Cache-Control" in res_html.headers
    _assert_security_headers(res_html.headers)

    res_js = client.get("/app.js", headers={"Accept-Encoding": "gzip"})
    assert res_js.status_code == 200
    assert res_js.headers["Cache-Control"] == "public, max-age=3600"
    assert res_js.headers.get("Content-Encoding") == "gzip"
    _assert_security_headers(res_js.headers)

    res_missing = client.get("/does-not-exist.js")
    assert res_missing.status_code == 404
    _assert_security_headers(res_missing.headers)
