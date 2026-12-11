"""Asyncio band scoring queue (prototype) with clean swap-in interface for Redis/brokers."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from resqfraud.serve.schemas import AuditState


@dataclass
class BandJobRecord:
    job_id: str
    transaction_id: str
    features: list[float]
    audit_state: AuditState
    status: str = "QUEUED"
    q_x: float | None = None
    fused_score: float | None = None
    backend_used: str | None = None
    latency_ms: float | None = None
    error: str | None = None
    created_at: float = field(default_factory=time.perf_counter)


class AsyncBandQueue:
    """In-process asyncio worker queue for asynchronous quantum/surrogate band scoring."""

    def __init__(
        self,
        scorer_fn: Callable[[list[float], AuditState], tuple[float, float, str]],
    ) -> None:
        self._scorer_fn = scorer_fn
        self._queue: asyncio.Queue[str] | None = None
        self._jobs: dict[str, BandJobRecord] = {}
        self._worker_task: asyncio.Task | None = None

    def _ensure_queue(self) -> asyncio.Queue[str]:
        if self._queue is None:
            self._queue = asyncio.Queue()
        return self._queue

    def start(self) -> None:
        self._ensure_queue()
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker_loop())

    async def stop(self) -> None:
        if self._worker_task is not None and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

    def depth(self) -> int:
        return self._queue.qsize() if self._queue is not None else 0

    def enqueue(self, transaction_id: str, features: list[float], audit_state: AuditState) -> BandJobRecord:
        q = self._ensure_queue()
        job_id = uuid.uuid4().hex[:12]
        rec = BandJobRecord(
            job_id=job_id,
            transaction_id=transaction_id,
            features=features,
            audit_state=audit_state,
        )
        self._jobs[job_id] = rec
        q.put_nowait(job_id)
        return rec

    def get(self, job_id: str) -> BandJobRecord | None:
        return self._jobs.get(job_id)

    async def _worker_loop(self) -> None:
        q = self._ensure_queue()
        while True:
            job_id = await q.get()
            rec = self._jobs.get(job_id)
            if rec is None:
                q.task_done()
                continue
            rec.status = "RUNNING"
            t0 = time.perf_counter()
            try:
                q_val, fused, backend = await asyncio.to_thread(
                    self._scorer_fn, rec.features, rec.audit_state
                )
                rec.q_x = q_val
                rec.fused_score = fused
                rec.backend_used = backend
                rec.status = "DONE"
            except Exception as exc:  # pragma: no cover
                rec.status = "FAILED"
                rec.error = str(exc)
            finally:
                rec.latency_ms = (time.perf_counter() - t0) * 1000.0
                q.task_done()
