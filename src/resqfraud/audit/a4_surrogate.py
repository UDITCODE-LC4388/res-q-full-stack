"""A4 Surrogate test: checks if a cheap CPU surrogate reproduces quantum q(x)."""

from __future__ import annotations

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import average_precision_score

from resqfraud.head.surrogate import KernelSurrogate


def run_a4_surrogate(
    Z_train: np.ndarray,
    q_train: np.ndarray,
    Z_val: np.ndarray,
    q_val: np.ndarray,
    y_val: np.ndarray,
    thresholds: dict,
    gamma: float = 0.5,
    seed: int = 0,
) -> dict:
    """Fit CPU surrogate on (Z_train, q_train) and evaluate agreement on held-out band."""
    surr = KernelSurrogate(gamma=gamma, seed=seed).fit(Z_train, q_train)
    q_surr = surr.predict(Z_val)

    rho, _ = spearmanr(q_val, q_surr)
    rho = 0.0 if np.isnan(rho) else float(rho)
    rmse = float(np.sqrt(np.mean((q_val - q_surr) ** 2)))

    prauc_q = float(average_precision_score(y_val, q_val)) if np.sum(y_val) > 0 else 0.0
    prauc_s = float(average_precision_score(y_val, q_surr)) if np.sum(y_val) > 0 else 0.0
    prauc_gap = abs(prauc_q - prauc_s)

    # If surrogate reproduces quantum well (high Spearman AND small PR-AUC gap),
    # then quantum does NOT pass A4 exclusivity -> PARTIAL state deploys surrogate.
    reproduced = (
        rho >= thresholds.get("max_spearman_for_pass", 0.92)
        and prauc_gap <= thresholds.get("max_prauc_gap_for_pass", 0.02)
    )
    return {
        "reproduced_by_surrogate": bool(reproduced),
        "passed_exclusivity": bool(not reproduced),
        "spearman": rho,
        "rmse": rmse,
        "prauc_quantum": prauc_q,
        "prauc_surrogate": prauc_s,
        "prauc_gap": float(prauc_gap),
        "surrogate_model": surr,
    }
