"""A1 Concentration diagnostic: off-diagonal variance, spectrum flatness, effective rank."""

from __future__ import annotations

import numpy as np


def gram_concentration_metrics(K: np.ndarray) -> dict[str, float]:
    """Compute off-diagonal variance, spectrum flatness, and effective rank."""
    n = K.shape[0]
    mask = ~np.eye(n, dtype=bool)
    offdiag = K[mask]
    offdiag_var = float(np.var(offdiag)) if len(offdiag) > 0 else 0.0

    eigvals = np.maximum(np.linalg.eigvalsh(0.5 * (K + K.T)), 1e-12)
    probs = eigvals / np.sum(eigvals)
    eff_rank = float(np.exp(-np.sum(probs * np.log(probs + 1e-12))))
    geom_mean = float(np.exp(np.mean(np.log(eigvals))))
    arith_mean = float(np.mean(eigvals))
    flatness = geom_mean / max(arith_mean, 1e-12)

    return {
        "offdiag_var": offdiag_var,
        "effective_rank": eff_rank,
        "effective_rank_ratio": eff_rank / max(1, n),
        "spectrum_flatness": flatness,
    }


def run_a1_concentration(
    K_quantum: np.ndarray,
    K_rbf: np.ndarray,
    thresholds: dict,
) -> dict:
    """Run A1 Concentration test comparing quantum Gram matrix vs matched RBF."""
    q_m = gram_concentration_metrics(K_quantum)
    c_m = gram_concentration_metrics(K_rbf)
    var_ratio = q_m["offdiag_var"] / max(c_m["offdiag_var"], 1e-12)

    passed = (
        q_m["offdiag_var"] >= thresholds.get("min_offdiag_var_floor", 1e-5)
        and var_ratio >= thresholds.get("min_offdiag_var_ratio_vs_rbf", 0.10)
        and q_m["effective_rank_ratio"] >= thresholds.get("min_effective_rank_ratio", 0.25)
    )
    return {
        "passed": bool(passed),
        "quantum": q_m,
        "rbf": c_m,
        "var_ratio_vs_rbf": float(var_ratio),
    }
