"""A5 Positive Control: synthetic labels maximizing g_CQ on the real Gram matrix."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold
from sklearn.svm import SVC

from resqfraud.audit.a2_geometric_difference import _normalize_trace


def run_a5_positive_control(
    K_Q: np.ndarray,
    K_C: np.ndarray,
    thresholds: dict,
    seed: int = 0,
) -> dict:
    """Construct labels from the leading eigenvector of sqrt(K_Q)(K_C + lam I)^-1 sqrt(K_Q).

    Quantum must beat classical here; otherwise the audit instrument is flagged invalid.
    """
    lam = 1e-3
    KQ_n = _normalize_trace(K_Q)
    KC_n = _normalize_trace(K_C)
    n = KQ_n.shape[0]

    evals_q, evecs_q = np.linalg.eigh(KQ_n)
    sqrt_KQ = (evecs_q * np.sqrt(np.maximum(evals_q, 0.0))) @ evecs_q.T
    M = sqrt_KQ @ np.linalg.inv(KC_n + lam * np.eye(n)) @ sqrt_KQ
    M = 0.5 * (M + M.T)
    _, vecs = np.linalg.eigh(M)
    top_vec = vecs[:, -1]
    y_syn = (top_vec >= np.median(top_vec)).astype(int)

    skf = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)
    oof_q = np.zeros(n, dtype=np.float64)
    oof_c = np.zeros(n, dtype=np.float64)

    for tr, va in skf.split(KQ_n, y_syn):
        clf_q = SVC(C=1.0, kernel="precomputed", probability=True, random_state=seed)
        clf_q.fit(KQ_n[np.ix_(tr, tr)], y_syn[tr])
        oof_q[va] = clf_q.predict_proba(KQ_n[np.ix_(va, tr)])[:, 1]

        clf_c = SVC(C=1.0, kernel="precomputed", probability=True, random_state=seed)
        clf_c.fit(KC_n[np.ix_(tr, tr)], y_syn[tr])
        oof_c[va] = clf_c.predict_proba(KC_n[np.ix_(va, tr)])[:, 1]

    prauc_q = float(average_precision_score(y_syn, oof_q))
    prauc_c = float(average_precision_score(y_syn, oof_c))
    margin = prauc_q - prauc_c
    passed = margin >= thresholds.get("min_svm_prauc_margin", 0.03)

    return {
        "passed": bool(passed),
        "prauc_quantum_syn": prauc_q,
        "prauc_classical_syn": prauc_c,
        "margin": float(margin),
    }
