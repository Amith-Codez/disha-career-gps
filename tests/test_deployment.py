from __future__ import annotations

import json

from api.index import app as vercel_app
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import BASE_DIR, SECURITY_HEADERS


def test_vercel_config_and_entrypoint() -> None:
    assert isinstance(vercel_app, FastAPI)
    client = TestClient(vercel_app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    vercel_config = json.loads((BASE_DIR / "vercel.json").read_text(encoding="utf-8"))
    builds = vercel_config["builds"]
    routes = vercel_config["routes"]

    assert any(b["src"] == "api/index.py" and b["use"] == "@vercel/python" for b in builds)
    assert any(b["src"] == "public/**" and b["use"] == "@vercel/static" for b in builds)
    assert any(r.get("src") == "/api/(.*)" and r.get("dest") == "/api/index.py" for r in routes)
    assert any(r.get("src") == "/(.*)" and r.get("dest") == "/public/$1" for r in routes)

    header_routes = [r for r in routes if "headers" in r]
    assert header_routes, "Expected security headers route in vercel.json"
    configured_headers = header_routes[0]["headers"]
    for key, value in SECURITY_HEADERS.items():
        assert configured_headers.get(key) == value

    req_text = (BASE_DIR / "requirements.txt").read_text(encoding="utf-8").lower()
    for runtime_pkg in ("fastapi", "uvicorn", "pydantic", "google-genai"):
        assert runtime_pkg in req_text
    for dev_pkg in ("pytest", "mypy", "ruff", "httpx"):
        assert dev_pkg not in req_text


def test_dockerfile_non_root_and_port() -> None:
    dockerfile = (BASE_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.12-slim" in dockerfile
    assert "requirements.txt" in dockerfile
    assert "requirements-dev.txt" not in dockerfile
    assert "USER disha" in dockerfile
    assert "uvicorn app.main:app" in dockerfile
    assert "PORT" in dockerfile

    dockerignore = (BASE_DIR / ".dockerignore").read_text(encoding="utf-8")
    for ignored in (".env", ".venv/", ".git/", "tests/", "__pycache__/", ".coverage"):
        assert ignored in dockerignore
