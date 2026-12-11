"""Pydantic schemas for the ResQ-Fraud FastAPI service."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AuditState = Literal["PASS", "PARTIAL", "FAIL"]


class ScoreRequest(BaseModel):
    transaction_id: str
    features: list[float]
    dataset: str = "ulb"


class ShapAttribution(BaseModel):
    feature: str
    shap_value: float


class ScoreResponse(BaseModel):
    transaction_id: str
    p_c: float
    in_band: bool
    audit_state: AuditState
    score: float
    decision: Literal["APPROVE", "REVIEW_QUEUE", "ALERT"]
    latency_ms: float
    top_shap_features: list[ShapAttribution] = Field(default_factory=list)


class BandJobRequest(BaseModel):
    transaction_id: str
    features: list[float]


class BandJobCreateResponse(BaseModel):
    job_id: str
    status: Literal["QUEUED", "RUNNING", "DONE", "FAILED"]
    audit_state: AuditState


class BandJobStatusResponse(BaseModel):
    job_id: str
    transaction_id: str
    status: Literal["QUEUED", "RUNNING", "DONE", "FAILED"]
    audit_state: AuditState
    q_x: float | None = None
    fused_score: float | None = None
    backend_used: str | None = None
    latency_ms: float | None = None
    error: str | None = None


class AuditStateUpdateRequest(BaseModel):
    state: AuditState
