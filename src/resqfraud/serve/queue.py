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
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._jobs: dict[str, BandJobRecord] = {}
        self._worker_task: asyncio.Task | None = None

    def start(self) -> None:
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
        return self._queue.qsize()

    def enqueue(self, transaction_id: str, features: list[float], audit_state: AuditState) -> BandJobRecord:
        job_id = uuid.uuid4().hex[:12]
        rec = BandJobRecord(
            job_id=job_id,
            transaction_id=transaction_id,
            features=features,
            audit_state=audit_state,
        )
        self._jobs[job_id] = rec
        self._queue.put_nowait(job_id)
        return rec

    def get(self, job_id: str) -> BandJobRecord | None:
        return self._jobs.get(job_id)

    async def _worker_loop(self) -> None:
        while True:
            job_id = await self._queue.get()
            rec = self._jobs.get(job_id)
            if rec is None:
                self._queue.task_done()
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
                self._queue.task_done()
