"""Integration tests for FastAPI service across PASS, PARTIAL, and FAIL audit states."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from resqfraud.serve.api import create_app


def _poll_job(client: TestClient, job_id: str, timeout_s: float = 2.0) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        resp = client.get(f"/v1/band/jobs/{job_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("DONE", "FAILED"):
            return data
        time.sleep(0.02)
    raise AssertionError(f"Job {job_id} did not finish in time")


def test_api_pass_partial_fail_states() -> None:
    app = create_app()
    with TestClient(app) as client:
        # Health & Prometheus metrics
        assert client.get("/v1/health").status_code == 200
        assert client.get("/metrics").status_code == 200

        features = [0.2, -0.4, 0.1, 0.3, -0.2, 0.5, 0.0, -0.1]

        # 1. PASS state -> numpy_projected_kernel
        assert client.post("/v1/audit/state", json={"state": "PASS"}).status_code == 200
        s_resp = client.post("/v1/score", json={"transaction_id": "tx-1", "features": features})
        assert s_resp.status_code == 200
        assert s_resp.json()["audit_state"] == "PASS"

        j_pass = client.post("/v1/band/jobs", json={"transaction_id": "tx-1", "features": features}).json()
        done_pass = _poll_job(client, j_pass["job_id"])
        assert done_pass["status"] == "DONE"
        assert done_pass["backend_used"] == "numpy_projected_kernel"

        # 2. PARTIAL state -> cpu_surrogate
        assert client.post("/v1/audit/state", json={"state": "PARTIAL"}).status_code == 200
        j_part = client.post("/v1/band/jobs", json={"transaction_id": "tx-2", "features": features}).json()
        done_part = _poll_job(client, j_part["job_id"])
        assert done_part["status"] == "DONE"
        assert done_part["backend_used"] == "cpu_surrogate"

        # 3. FAIL state -> classical_only with q_x == 0.0
        assert client.post("/v1/audit/state", json={"state": "FAIL"}).status_code == 200
        j_fail = client.post("/v1/band/jobs", json={"transaction_id": "tx-3", "features": features}).json()
        done_fail = _poll_job(client, j_fail["job_id"])
        assert done_fail["status"] == "DONE"
        assert done_fail["backend_used"] == "classical_only"
        assert done_fail["q_x"] == 0.0
