"""Uncertain band router and band-size sweep (Gate G1 & H1)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class BandSpec:
    """Frozen band thresholds and validation statistics."""

    B_pct: float
    tau_alert: float
    tau_lo: float
    tau_hi: float
    n_band: int
    n_fraud_band: int
    band_fraud_rate: float
    stream_fraud_rate: float
    coverage_C_B: float  # share of classical errors falling inside the band


def _classical_error_mask(p_c: np.ndarray, y: np.ndarray, tau_alert: float) -> np.ndarray:
    y_hat = (p_c >= tau_alert).astype(int)
    return y_hat != y


class BandRouter:
    """Routes transactions with tau_lo <= p_c <= tau_hi to the quantum/kernel branch."""

    def __init__(self, spec: BandSpec | None = None) -> None:
        self.spec = spec

    def fit(
        self,
        p_c_val: np.ndarray,
        y_val: np.ndarray,
        B_pct: float = 2.0,
        recall_k_per_10k: float = 25.0,
    ) -> BandRouter:
        """Fit tau_alert and (tau_lo, tau_hi) on validation data only."""
        k_count = max(1, int(round(len(p_c_val) * (recall_k_per_10k / 10000.0))))
        sorted_desc = np.sort(p_c_val)[::-1]
        tau_alert = float(sorted_desc[min(k_count - 1, len(sorted_desc) - 1)])

        # Select B_pct% of rows nearest to tau_alert
        dist = np.abs(p_c_val - tau_alert)
        n_target = max(1, int(round(len(p_c_val) * (B_pct / 100.0))))
        nearest_idx = np.argpartition(dist, min(n_target - 1, len(dist) - 1))[:n_target]
        band_scores = p_c_val[nearest_idx]
        tau_lo = float(np.min(band_scores))
        tau_hi = float(np.max(band_scores))

        in_band = (p_c_val >= tau_lo) & (p_c_val <= tau_hi)
        err_mask = _classical_error_mask(p_c_val, y_val, tau_alert)
        n_err = int(np.sum(err_mask))
        cov = float(np.sum(err_mask & in_band) / n_err) if n_err > 0 else 0.0

        self.spec = BandSpec(
            B_pct=B_pct,
            tau_alert=tau_alert,
            tau_lo=tau_lo,
            tau_hi=tau_hi,
            n_band=int(np.sum(in_band)),
            n_fraud_band=int(np.sum(y_val[in_band])),
            band_fraud_rate=float(np.mean(y_val[in_band])) if np.any(in_band) else 0.0,
            stream_fraud_rate=float(np.mean(y_val)),
            coverage_C_B=cov,
        )
        return self

    def in_band_mask(self, p_c: np.ndarray) -> np.ndarray:
        if self.spec is None:
            raise RuntimeError("BandRouter must be fit before routing.")
        return (p_c >= self.spec.tau_lo) & (p_c <= self.spec.tau_hi)


def sweep_band_coverage(
    p_c: np.ndarray,
    y: np.ndarray,
    sweep_pct: Sequence[float] = (1.0, 2.0, 5.0, 10.0, 22.0),
    recall_k_per_10k: float = 25.0,
) -> list[BandSpec]:
    """Sweep B% on validation/OOF scores and return BandSpec per B."""
    results: list[BandSpec] = []
    for b in sweep_pct:
        router = BandRouter().fit(p_c, y, B_pct=float(b), recall_k_per_10k=recall_k_per_10k)
        assert router.spec is not None
        results.append(router.spec)
    return results
