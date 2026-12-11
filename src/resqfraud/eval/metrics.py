"""Evaluation metrics: PR-AUC, Recall@K per 10,000, Expected Cost, ECE."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from sklearn.metrics import average_precision_score

from resqfraud.classical.calibrate import expected_calibration_error


def recall_at_k_per_10k(y_true: np.ndarray, scores: np.ndarray, k_per_10k: float) -> float:
    """Fraction of all frauds caught in the top K alerts per 10,000 transactions."""
    n_pos = int(np.sum(y_true == 1))
    if n_pos == 0:
        return 0.0
    n_alerts = max(1, int(round(len(y_true) * (k_per_10k / 10000.0))))
    top_idx = np.argpartition(scores, -min(n_alerts, len(scores)))[-n_alerts:]
    return float(np.sum(y_true[top_idx]) / n_pos)


def expected_cost(
    y_true: np.ndarray,
    scores: np.ndarray,
    threshold: float,
    fn_fp_ratio: float = 50.0,
) -> float:
    """Mean normalized cost per transaction: (C_FN * FN + 1 * FP) / N."""
    y_hat = (scores >= threshold).astype(int)
    fn = float(np.sum((y_true == 1) & (y_hat == 0)))
    fp = float(np.sum((y_true == 0) & (y_hat == 1)))
    return (fn_fp_ratio * fn + fp) / max(1, len(y_true))


def compute_all_metrics(
    y_true: np.ndarray,
    scores: np.ndarray,
    probs: np.ndarray,
    tau_alert: float,
    k_list: Sequence[int] = (10, 25, 50),
    cost_ratios: Sequence[int] = (10, 50, 100),
) -> dict[str, float]:
    """Compute full metric suite for an evaluation arm."""
    out: dict[str, float] = {
        "pr_auc": float(average_precision_score(y_true, scores)) if np.sum(y_true) > 0 else 0.0,
        "ece": expected_calibration_error(y_true, probs),
    }
    for k in k_list:
        out[f"recall_at_{k}_per_10k"] = recall_at_k_per_10k(y_true, scores, k)
    for r in cost_ratios:
        out[f"expected_cost_r{r}"] = expected_cost(y_true, probs, tau_alert, fn_fp_ratio=float(r))
    return out
