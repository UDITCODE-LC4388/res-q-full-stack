"""Security and deployment protection tests for the FastAPI service."""

from __future__ import annotations

import os
from fastapi.testclient import TestClient

from resqfraud.serve.api import create_app
from resqfraud.serve.security import SlidingWindowRateLimiter


def test_security_headers_and_status() -> None:
    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/v1/security/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["rate_limiting"] is True
        assert body["security_headers"] is True
        assert body["path_traversal_guard"] is True
        assert body["quantum_bounds_guard"] is True

        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"
        assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert "Content-Security-Policy" in resp.headers


def test_path_traversal_and_input_bounds_blocked() -> None:
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/v1/dashboard/summary?dataset=../../etc/passwd").status_code == 400
        assert client.get("/v1/dashboard/replay?limit=5000").status_code == 400
        assert client.post("/v1/console/input", json={"control": "DROP_TABLE"}).status_code == 400
        # Oversized qubit count (>12) and shots (>16384) blocked
        assert client.post("/v1/quantum/simulate", json={"z": [0.1] * 13, "shots": 100}).status_code == 400
        assert client.post("/v1/quantum/simulate", json={"z": [0.1] * 4, "shots": 99999}).status_code == 400


def test_api_key_authentication(monkeypatch) -> None:
    monkeypatch.setenv("RESQ_API_KEY", "super-secret-prod-token")
    app = create_app()
    with TestClient(app) as client:
        # Unauthenticated mutating call rejected
        r_unauth = client.post("/v1/audit/state", json={"state": "FAIL"})
        assert r_unauth.status_code == 401

        # Authenticated call succeeds
        r_auth = client.post(
            "/v1/audit/state",
            json={"state": "FAIL"},
            headers={"X-API-Key": "super-secret-prod-token"},
        )
        assert r_auth.status_code == 200
        assert r_auth.json()["audit_state"] == "FAIL"


def test_sliding_window_rate_limiter() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60)
    assert limiter.allow("10.0.0.1")[0] is True
    assert limiter.allow("10.0.0.1")[0] is True
    assert limiter.allow("10.0.0.1")[0] is True
    allowed, retry_after = limiter.allow("10.0.0.1")
    assert allowed is False
    assert retry_after >= 1
