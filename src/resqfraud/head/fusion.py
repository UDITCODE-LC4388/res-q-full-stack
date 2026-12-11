"""Score fusion: s = logit(p_c) + alpha * q(x) with validation-fit alpha."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score


def logit(p: np.ndarray | float, eps: float = 1e-6) -> np.ndarray | float:
    """Numerically safe logit transform."""
    p_c = np.clip(p, eps, 1.0 - eps)
    return np.log(p_c / (1.0 - p_c))


class FusionModel:
    """Combines classical calibrated probability p_c with band score q(x)."""

    def __init__(self, alpha: float = 0.0) -> None:
        self.alpha = alpha

    def fit(
        self,
        p_c_val: np.ndarray,
        q_val_band: np.ndarray,
        in_band_mask: np.ndarray,
        y_val: np.ndarray,
        alpha_grid: np.ndarray | None = None,
    ) -> FusionModel:
        if alpha_grid is None:
            alpha_grid = np.linspace(0.0, 2.0, 41)

        base_logits = np.asarray(logit(p_c_val), dtype=np.float64)
        best_alpha = 0.0
        best_score = float(average_precision_score(y_val, base_logits))

        for a in alpha_grid:
            s = base_logits.copy()
            s[in_band_mask] += float(a) * q_val_band
            ap = float(average_precision_score(y_val, s))
            if ap > best_score:
                best_score = ap
                best_alpha = float(a)

        self.alpha = best_alpha
        return self

    def score(
        self,
        p_c: np.ndarray,
        q_band: np.ndarray | None = None,
        in_band_mask: np.ndarray | None = None,
        audit_state: str = "PASS",
    ) -> np.ndarray:
        """Compute final score s respecting audit_state (PASS/PARTIAL/FAIL)."""
        s = np.asarray(logit(p_c), dtype=np.float64).copy()
        if audit_state in ("PASS", "PARTIAL") and q_band is not None and in_band_mask is not None:
            s[in_band_mask] += self.alpha * q_band
        return s

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"alpha": self.alpha}, f, indent=2)

    @classmethod
    def load(cls, path: str | Path) -> FusionModel:
        with open(path, "r", encoding="utf-8") as f:
            return cls(alpha=float(json.load(f)["alpha"]))
