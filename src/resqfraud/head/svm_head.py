"""Precomputed-kernel SVM head with CV C-tuning and Platt-scaled logit output q(x)."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold
from sklearn.svm import SVC


def _prob_to_logit(p: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    p_c = np.clip(p, eps, 1.0 - eps)
    return np.log(p_c / (1.0 - p_c))


class PrecomputedKernelSVM:
    """SVC with precomputed Gram matrix, CV-selected C, class weights, and Platt scaling."""

    def __init__(self, c_grid: tuple[float, ...] = (0.1, 1.0, 10.0), seed: int = 0) -> None:
        self.c_grid = c_grid
        self.seed = seed
        self.best_c: float = 1.0
        self.svc: SVC | None = None

    def fit(self, K_train: np.ndarray, y_train: np.ndarray) -> PrecomputedKernelSVM:
        n_pos = int(np.sum(y_train == 1))
        n_neg = int(np.sum(y_train == 0))
        n_splits = min(3, n_pos, n_neg)

        if n_splits >= 2:
            skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=self.seed)
            best_score = -1.0
            for c_val in self.c_grid:
                oof = np.zeros(len(y_train), dtype=np.float64)
                for tr, va in skf.split(K_train, y_train):
                    clf = SVC(
                        C=c_val,
                        kernel="precomputed",
                        class_weight="balanced",
                        probability=True,
                        max_iter=3000,
                        random_state=self.seed,
                    )
                    clf.fit(K_train[np.ix_(tr, tr)], y_train[tr])
                    oof[va] = clf.predict_proba(K_train[np.ix_(va, tr)])[:, 1]
                score = float(average_precision_score(y_train, oof))
                if score > best_score:
                    best_score = score
                    self.best_c = c_val

        self.svc = SVC(
            C=self.best_c,
            kernel="precomputed",
            class_weight="balanced",
            probability=True,
            max_iter=3000,
            random_state=self.seed,
        )
        self.svc.fit(K_train, y_train)
        return self

    def predict_q(self, K_eval_train: np.ndarray) -> np.ndarray:
        """Return calibrated logit contribution q(x) from K(eval, train)."""
        if self.svc is None:
            raise RuntimeError("PrecomputedKernelSVM must be fit before predict_q.")
        probs = self.svc.predict_proba(K_eval_train)[:, 1]
        return _prob_to_logit(probs)
