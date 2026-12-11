"""Isotonic calibration and Expected Calibration Error (ECE)."""

from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss


def expected_calibration_error(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = 15,
) -> float:
    """Compute weighted Expected Calibration Error (ECE)."""
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        if i == n_bins - 1:
            mask = (y_prob >= lo) & (y_prob <= hi)
        else:
            mask = (y_prob >= lo) & (y_prob < hi)
        count = int(np.sum(mask))
        if count > 0:
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (count / n) * abs(acc - conf)
    return float(ece)


class IsotonicCalibrator:
    """Isotonic regression calibrator fit strictly on validation predictions."""

    def __init__(self, eps: float = 1e-6) -> None:
        self.eps = eps
        self._iso = IsotonicRegression(y_min=eps, y_max=1.0 - eps, out_of_bounds="clip")
        self.val_ece_before: float = 0.0
        self.val_ece_after: float = 0.0
        self.val_brier: float = 0.0

    def fit(self, raw_probs_val: np.ndarray, y_val: np.ndarray) -> IsotonicCalibrator:
        self.val_ece_before = expected_calibration_error(y_val, raw_probs_val)
        self._iso.fit(raw_probs_val, y_val)
        cal_val = self.transform(raw_probs_val)
        self.val_ece_after = expected_calibration_error(y_val, cal_val)
        self.val_brier = float(brier_score_loss(y_val, cal_val))
        return self

    def transform(self, raw_probs: np.ndarray) -> np.ndarray:
        p = self._iso.transform(np.asarray(raw_probs, dtype=np.float64))
        return np.clip(p, self.eps, 1.0 - self.eps)
