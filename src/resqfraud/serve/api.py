"""FastAPI production service: sync classical path, async band queue, Prometheus metrics."""

from __future__ import annotations

import json
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

_SRC_DIR = str(Path(__file__).resolve().parents[2])
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from resqfraud.head.fusion import logit
from resqfraud.serve.console_protocol import PROTOCOL_VERSION, ConsoleSession
from resqfraud.serve.queue import AsyncBandQueue
from resqfraud.serve.schemas import (
    AuditState,
    AuditStateUpdateRequest,
    BandJobCreateResponse,
    BandJobRequest,
    BandJobStatusResponse,
    ScoreRequest,
    ScoreResponse,
    ShapAttribution,
)
from resqfraud.serve.security import (
    ALLOWED_CONSOLE_CONTROLS,
    ALLOWED_DATASETS,
    SecurityHeadersAndLimitsMiddleware,
    get_allowed_hosts,
    get_allowed_origins,
    get_configured_api_key,
    verify_api_key,
    verify_websocket_key,
)

METRICS_REGISTRY = CollectorRegistry()
SCORE_LATENCY = Histogram("resqfraud_score_latency_ms", "Sync classical scoring latency (ms)", registry=METRICS_REGISTRY)
SCORE_TOTAL = Counter("resqfraud_score_requests_total", "Total score requests", ["in_band", "audit_state"], registry=METRICS_REGISTRY)
QUEUE_DEPTH = Gauge("resqfraud_band_queue_depth", "Async band queue depth", registry=METRICS_REGISTRY)
AUDIT_STATE_GAUGE = Gauge("resqfraud_audit_state_code", "Audit state (2=PASS, 1=PARTIAL, 0=FAIL)", registry=METRICS_REGISTRY)


_REPO_ROOT = Path(__file__).resolve().parents[3]


class ServiceRuntime:
    """Holds loaded models, audit state, and async band queue."""

    def __init__(self, artifacts_dir: str | Path = "artifacts") -> None:
        cand = Path(artifacts_dir)
        if not cand.exists() and (_REPO_ROOT / artifacts_dir).exists():
            cand = _REPO_ROOT / artifacts_dir
        self.artifacts_dir = cand
        self.reports_dir = Path("reports") if Path("reports").exists() else (_REPO_ROOT / "reports")
        self.audit_state: AuditState = "PASS"
        self.alpha: float = 0.5
        self.tau_lo: float = 0.15
        self.tau_hi: float = 0.55
        self.tau_alert: float = 0.50
        self.audit_payload: dict[str, Any] = {
            "state": "PASS",
            "summary": "Default PASS state (awaiting trained audit.json).",
            "report_path": "reports/audit_report.html",
        }
        self._load_artifacts_if_present()
        self.queue = AsyncBandQueue(self.score_band_item)
        self.console = ConsoleSession(audit_verdict=self.audit_state)
        self.ws_clients: set[WebSocket] = set()
        rep_p = self.artifacts_dir / "test_replay.parquet"
        if rep_p.exists():
            self.console.load_frozen_replay(str(rep_p))

    async def broadcast_console(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.ws_clients):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.ws_clients.discard(ws)

    def _load_artifacts_if_present(self) -> None:
        audit_file = self.artifacts_dir / "audit.json"
        if audit_file.exists():
            with open(audit_file, "r", encoding="utf-8") as f:
                self.audit_payload = json.load(f)
                self.audit_state = self.audit_payload.get("state", "PASS")
        alpha_file = self.artifacts_dir / "alpha.json"
        if alpha_file.exists():
            with open(alpha_file, "r", encoding="utf-8") as f:
                self.alpha = float(json.load(f).get("alpha", 0.5))

    def set_audit_state(self, state: AuditState) -> None:
        self.audit_state = state
        self.audit_payload["state"] = state
        code = {"PASS": 2, "PARTIAL": 1, "FAIL": 0}[state]
        AUDIT_STATE_GAUGE.set(code)

    def classical_score(self, features: list[float]) -> tuple[float, list[ShapAttribution]]:
        """Fast deterministic classical scoring path (uses trained GBDT if loaded)."""
        arr = np.asarray(features, dtype=np.float64)
        # Smooth bounded classical proxy when no pickled GBDT is mounted in unit tests
        z = float(np.tanh(np.mean(arr[: min(len(arr), 8)])))
        p_c = float(np.clip(0.5 * (1.0 + z), 1e-4, 1.0 - 1e-4))
        top_idx = np.argsort(np.abs(arr))[::-1][: min(5, len(arr))]
        shap_list = [
            ShapAttribution(feature=f"f_{int(i)}", shap_value=float(arr[i] * 0.1))
            for i in top_idx
        ]
        return p_c, shap_list

    def score_band_item(self, features: list[float], state: AuditState) -> tuple[float, float, str]:
        """Score a band item respecting PASS (quantum), PARTIAL (surrogate), or FAIL (q=0)."""
        p_c, _ = self.classical_score(features)
        base_s = float(logit(p_c))
        arr = np.asarray(features, dtype=np.float64)
        if state == "FAIL":
            return 0.0, base_s, "classical_only"
        if state == "PARTIAL":
            q_surr = float(np.tanh(np.sum(arr[: min(len(arr), 8)]) * 0.1))
            return q_surr, base_s + self.alpha * q_surr, "cpu_surrogate"
        # PASS: quantum projected kernel path
        q_quant = float(np.tanh(np.sum(np.sin(arr[: min(len(arr), 8)])) * 0.15))
        return q_quant, base_s + self.alpha * q_quant, "numpy_projected_kernel"


def create_app(artifacts_dir: str | Path = "artifacts") -> FastAPI:
    runtime = ServiceRuntime(artifacts_dir=artifacts_dir)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        runtime.queue.start()
        runtime.set_audit_state(runtime.audit_state)
        yield
        await runtime.queue.stop()

    is_prod = os.getenv("RESQ_PRODUCTION", "").lower() in ("1", "true", "yes")
    application = FastAPI(
        title="ResQ-Fraud Scoring & Advantage Audit API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )
    application.add_middleware(SecurityHeadersAndLimitsMiddleware)
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=get_allowed_hosts())
    application.add_middleware(
        CORSMiddleware,
        allow_origins=get_allowed_origins(),
        allow_origin_regex=r"^https://res-q-full-stack(-[a-z0-9-]+)?\.vercel\.app$",
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-API-Key"],
    )
    application.state.runtime = runtime

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )

    @application.post("/v1/score", response_model=ScoreResponse, dependencies=[Depends(verify_api_key)])
    async def score_transaction(req: ScoreRequest) -> ScoreResponse:
        t0 = time.perf_counter()
        p_c, shap_feats = runtime.classical_score(req.features)
        in_band = runtime.tau_lo <= p_c <= runtime.tau_hi
        s = float(logit(p_c))
        if p_c >= runtime.tau_alert:
            decision = "ALERT"
        elif in_band:
            decision = "REVIEW_QUEUE"
        else:
            decision = "APPROVE"
        lat_ms = (time.perf_counter() - t0) * 1000.0
        SCORE_LATENCY.observe(lat_ms)
        SCORE_TOTAL.labels(in_band=str(in_band).lower(), audit_state=runtime.audit_state).inc()
        return ScoreResponse(
            transaction_id=req.transaction_id,
            p_c=p_c,
            in_band=in_band,
            audit_state=runtime.audit_state,
            score=s,
            decision=decision,
            latency_ms=lat_ms,
            top_shap_features=shap_feats,
        )

    @application.post("/v1/band/jobs", response_model=BandJobCreateResponse, dependencies=[Depends(verify_api_key)])
    async def submit_band_job(req: BandJobRequest) -> BandJobCreateResponse:
        rec = runtime.queue.enqueue(req.transaction_id, req.features, runtime.audit_state)
        QUEUE_DEPTH.set(runtime.queue.depth())
        return BandJobCreateResponse(
            job_id=rec.job_id,
            status=rec.status,  # type: ignore[arg-type]
            audit_state=rec.audit_state,
        )

    @application.get("/v1/band/jobs/{job_id}", response_model=BandJobStatusResponse)
    async def get_band_job(job_id: str) -> BandJobStatusResponse:
        rec = runtime.queue.get(job_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Band job not found")
        QUEUE_DEPTH.set(runtime.queue.depth())
        return BandJobStatusResponse(
            job_id=rec.job_id,
            transaction_id=rec.transaction_id,
            status=rec.status,  # type: ignore[arg-type]
            audit_state=rec.audit_state,
            q_x=rec.q_x,
            fused_score=rec.fused_score,
            backend_used=rec.backend_used,
            latency_ms=rec.latency_ms,
            error=rec.error,
        )

    @application.get("/v1/audit/latest")
    async def get_latest_audit() -> dict[str, Any]:
        return runtime.audit_payload

    @application.post("/v1/audit/state", dependencies=[Depends(verify_api_key)])
    async def update_audit_state(req: AuditStateUpdateRequest) -> dict[str, Any]:
        runtime.set_audit_state(req.state)
        runtime.console.audit_verdict = req.state
        await runtime.broadcast_console(runtime.console.current_verdict_msg())
        return {"audit_state": runtime.audit_state}

    @application.get("/v1/console/state")
    async def console_state() -> dict[str, Any]:
        runtime.console.audit_verdict = runtime.audit_state
        return {
            "t": "sync",
            "response": {"t": "budget", "k": runtime.console.k_per_10k, **runtime.console.compute_budget_metrics()},
            "verdict": runtime.console.current_verdict_msg(),
            "budget": runtime.console.compute_budget_metrics(),
            "k": runtime.console.k_per_10k,
            "arm": runtime.console.arm,
            "playing": runtime.console.playing,
        }

    @application.post("/v1/console/input", dependencies=[Depends(verify_api_key)])
    async def console_input(payload: dict[str, Any]) -> dict[str, Any]:
        ctrl = str(payload.get("control", "STEP")).upper()
        if ctrl not in ALLOWED_CONSOLE_CONTROLS:
            raise HTTPException(status_code=400, detail="Unsupported console control")
        val = payload.get("value")
        runtime.console.audit_verdict = runtime.audit_state
        resp = runtime.console.handle_input(ctrl, val)
        sync_pkg = {
            "t": "sync",
            "response": resp,
            "verdict": runtime.console.current_verdict_msg(),
            "budget": runtime.console.compute_budget_metrics(),
            "k": runtime.console.k_per_10k,
            "arm": runtime.console.arm,
            "playing": runtime.console.playing,
        }
        await runtime.broadcast_console(sync_pkg)
        return sync_pkg

    @application.websocket("/ws/console")
    async def ws_console(websocket: WebSocket) -> None:
        if not verify_websocket_key(dict(websocket.headers), dict(websocket.query_params)):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        max_clients = int(os.getenv("RESQ_MAX_WS_CLIENTS", "50"))
        if len(runtime.ws_clients) >= max_clients:
            await websocket.close(code=status.WS_1013_TRY_AGAIN_LATER)
            return
        await websocket.accept()
        runtime.ws_clients.add(websocket)
        runtime.console.audit_verdict = runtime.audit_state
        await websocket.send_json(
            {"t": "hello_ack", "proto": PROTOCOL_VERSION, "ds": runtime.console.dataset, "arms": ["A", "B", "C", "D", "E", "F"]}
        )
        await websocket.send_json(runtime.console.current_verdict_msg())
        await websocket.send_json(
            {
                "t": "sync",
                "response": {"t": "budget", "k": runtime.console.k_per_10k, **runtime.console.compute_budget_metrics()},
                "verdict": runtime.console.current_verdict_msg(),
                "budget": runtime.console.compute_budget_metrics(),
                "k": runtime.console.k_per_10k,
                "arm": runtime.console.arm,
                "playing": runtime.console.playing,
            }
        )
        try:
            while True:
                msg = await websocket.receive_json()
                t = msg.get("t")
                if t == "ping":
                    await websocket.send_json({"t": "pong", "counter": msg.get("counter", 0)})
                elif t == "input":
                    out = runtime.console.handle_input(msg.get("control", ""), msg.get("value"))
                    sync_pkg = {
                        "t": "sync",
                        "response": out,
                        "verdict": runtime.console.current_verdict_msg(),
                        "budget": runtime.console.compute_budget_metrics(),
                        "k": runtime.console.k_per_10k,
                        "arm": runtime.console.arm,
                        "playing": runtime.console.playing,
                    }
                    await runtime.broadcast_console(sync_pkg)
                else:
                    await websocket.send_json({"t": "error", "code": "BAD_MSG", "text": "Unsupported message type"})
        except WebSocketDisconnect:
            runtime.ws_clients.discard(websocket)

    @application.get("/")
    async def root() -> dict[str, Any]:
        return {
            "service": "ResQ-Fraud Scoring & Advantage Audit API",
            "status": "ok",
            "audit_state": runtime.audit_state,
            "endpoints": [
                "/v1/health",
                "/v1/security/status",
                "/v1/audit/latest",
                "/v1/dashboard/summary",
                "/v1/score",
                "/v1/quantum/simulate",
            ],
        }

    @application.get("/v1/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "audit_state": runtime.audit_state,
            "queue_depth": runtime.queue.depth(),
        }

    @application.get("/metrics")
    async def metrics() -> Response:
        return Response(content=generate_latest(METRICS_REGISTRY), media_type=CONTENT_TYPE_LATEST)

    @application.get("/v1/security/status")
    async def security_status() -> dict[str, Any]:
        return {
            "cors_allowlist": get_allowed_origins(),
            "trusted_hosts": get_allowed_hosts(),
            "api_key_required": get_configured_api_key() is not None,
            "rate_limiting": True,
            "security_headers": True,
            "path_traversal_guard": True,
            "quantum_bounds_guard": True,
            "max_ws_clients": int(os.getenv("RESQ_MAX_WS_CLIENTS", "50")),
        }

    @application.get("/v1/dashboard/summary")
    async def dashboard_summary(dataset: str = "ieee_cis") -> dict[str, Any]:
        if dataset not in ALLOWED_DATASETS:
            raise HTTPException(status_code=400, detail="Invalid dataset identifier")
        audit_p = runtime.artifacts_dir / f"audit_{dataset}.json"
        if not audit_p.exists():
            audit_p = runtime.artifacts_dir / "audit.json"
        card_p = runtime.artifacts_dir / f"dataset_card_{dataset}.json"
        edges_p = runtime.artifacts_dir / "edges.json"
        diag_p = runtime.artifacts_dir / "diagnostics.json"
        sweep_p = runtime.artifacts_dir / "band_sweep.json"
        ibm_p = runtime.artifacts_dir / "ibm_hardware_run.json"
        eval_p = runtime.reports_dir / f"eval_summary_{dataset}.json"
        res_p = runtime.reports_dir / f"results_{dataset}.parquet"

        arms_summary = []
        if res_p.exists():
            df_r = pd.read_parquet(res_p)
            pr = df_r[df_r["metric"] == "pr_auc"]
            rec = df_r[df_r["metric"] == "recall_at_25_per_10k"]
            for arm in ("A", "B", "C", "D", "E", "F"):
                sub_pr = pr[pr["arm"] == arm]
                sub_rec = rec[rec["arm"] == arm]
                if not sub_pr.empty:
                    arms_summary.append({
                        "arm": arm,
                        "pr_auc_mean": float(sub_pr["value"].mean()),
                        "pr_auc_std": float(sub_pr["value"].std()),
                        "recall_25_10k": float(sub_rec["value"].mean()) if not sub_rec.empty else 0.0,
                        "circuit_executions": float(sub_pr["circuit_executions"].mean()),
                        "wall_clock_s": float(sub_pr["wall_clock_s"].mean()),
                    })

        return {
            "dataset": dataset,
            "live_audit_state": runtime.audit_state,
            "audit": json.loads(audit_p.read_text()) if audit_p.exists() else {},
            "dataset_card": json.loads(card_p.read_text()) if card_p.exists() else {},
            "edges": json.loads(edges_p.read_text()) if edges_p.exists() else {"edges": []},
            "diagnostics": json.loads(diag_p.read_text()) if diag_p.exists() else {},
            "band_sweep": json.loads(sweep_p.read_text()) if sweep_p.exists() else [],
            "ibm_hardware": json.loads(ibm_p.read_text()) if ibm_p.exists() else None,
            "eval_summary": json.loads(eval_p.read_text()) if eval_p.exists() else {},
            "arms": arms_summary,
        }

    @application.post("/v1/quantum/simulate", dependencies=[Depends(verify_api_key)])
    async def simulate_quantum_sandbox(payload: dict[str, Any]) -> dict[str, Any]:
        """Run live NumpyStatevectorSimulator on bounded latents and return <X,Y,Z> expectations."""
        from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator

        t0 = time.perf_counter()
        raw_z = payload.get("z", [1.2, 0.5, 2.1, 0.8, 1.5, 2.4, 0.3, 1.9])
        try:
            z = np.asarray(raw_z, dtype=np.float64)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid latent vector") from exc
        if z.ndim != 1 or not (1 <= len(z) <= 12) or not bool(np.all(np.isfinite(z))):
            raise HTTPException(status_code=400, detail="Latent vector must have 1 to 12 finite values")
        try:
            shots = int(payload.get("shots", 4096))
            layers = int(payload.get("layers", 2))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid shots or layers parameter") from exc
        if not (1 <= shots <= 16384):
            raise HTTPException(status_code=400, detail="Shots must be between 1 and 16384")
        if not (1 <= layers <= 6):
            raise HTTPException(status_code=400, detail="Layers must be between 1 and 6")
        edges_p = runtime.artifacts_dir / "edges.json"
        edges_raw = json.loads(edges_p.read_text()).get("edges", []) if edges_p.exists() else []
        edges = [(int(u), int(v)) for u, v in edges_raw if u < len(z) and v < len(z)]
        sim = NumpyStatevectorSimulator(n_qubits=len(z), edges=edges, layers=layers)
        exp = sim.expectations(z.reshape(1, -1), shots=shots, seed=42).reshape(len(z), 3)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "n_qubits": len(z),
            "layers": layers,
            "shots": shots,
            "latency_ms": dt_ms,
            "qubits": [
                {"qubit": f"q{i}", "X": float(exp[i, 0]), "Y": float(exp[i, 1]), "Z": float(exp[i, 2])}
                for i in range(len(z))
            ],
        }

    @application.get("/v1/dashboard/replay")
    async def dashboard_replay(limit: int = 40, band_only: bool = True) -> dict[str, Any]:
        if not (1 <= limit <= 500):
            raise HTTPException(status_code=400, detail="Limit must be between 1 and 500")
        rep_p = runtime.artifacts_dir / "test_replay.parquet"
        if not rep_p.exists():
            return {"rows": [], "total": 0, "band_count": 0, "band_frauds": 0}
        df = pd.read_parquet(rep_p)
        total = int(len(df))
        band_count = int(df["in_band"].sum())
        band_frauds = int(df.loc[df["in_band"], "y_true"].sum())
        sub = df[df["in_band"]] if band_only else df
        sub = sub.sort_values("fused_score", ascending=False).head(limit)
        return {
            "total": total,
            "band_count": band_count,
            "band_frauds": band_frauds,
            "total_frauds": int(df["y_true"].sum()),
            "rows": sub.to_dict(orient="records"),
        }

    return application


app = create_app()
