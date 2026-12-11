"""A2 Geometric Difference g_CQ vs classical kernels and classical-classical null."""

from __future__ import annotations

import numpy as np

from resqfraud.quantum.kernels import repair_psd


def _normalize_trace(K: np.ndarray) -> np.ndarray:
    K_psd = repair_psd(K)
    tr = float(np.trace(K_psd))
    n = K_psd.shape[0]
    return K_psd * (n / max(tr, 1e-12))


def geometric_difference(K_Q: np.ndarray, K_C: np.ndarray, lambda_reg: float = 1e-3) -> float:
    """Compute g_CQ = sqrt(max_eig(sqrt(K_Q) (K_C + lambda I)^-1 sqrt(K_Q)))."""
    KQ_n = _normalize_trace(K_Q)
    KC_n = _normalize_trace(K_C)
    n = KQ_n.shape[0]

    evals_q, evecs_q = np.linalg.eigh(KQ_n)
    sqrt_KQ = (evecs_q * np.sqrt(np.maximum(evals_q, 0.0))) @ evecs_q.T

    inv_KC = np.linalg.inv(KC_n + lambda_reg * np.eye(n))
    M = sqrt_KQ @ inv_KC @ sqrt_KQ
    M = 0.5 * (M + M.T)
    max_eig = float(np.max(np.linalg.eigvalsh(M)))
    return float(np.sqrt(max(0.0, max_eig)))


def run_a2_geometric_difference(
    K_Q: np.ndarray,
    K_rbf: np.ndarray,
    K_poly: np.ndarray,
    thresholds: dict,
) -> dict:
    """Compare g_CQ against RBF, Poly, and the classical-classical null g(RBF, Poly)."""
    lam = float(thresholds.get("lambda_reg", 1e-3))
    g_q_rbf = geometric_difference(K_Q, K_rbf, lambda_reg=lam)
    g_q_poly = geometric_difference(K_Q, K_poly, lambda_reg=lam)
    g_null = geometric_difference(K_rbf, K_poly, lambda_reg=lam)

    g_min = min(g_q_rbf, g_q_poly)
    ratio_vs_null = g_min / max(g_null, 1e-12)
    passed = (
        g_min >= thresholds.get("min_g_cq_abs", 1.05)
        and ratio_vs_null >= thresholds.get("min_g_cq_vs_null_ratio", 1.15)
    )
    return {
        "passed": bool(passed),
        "g_q_vs_rbf": float(g_q_rbf),
        "g_q_vs_poly": float(g_q_poly),
        "g_classical_null": float(g_null),
        "ratio_vs_null": float(ratio_vs_null),
    }
