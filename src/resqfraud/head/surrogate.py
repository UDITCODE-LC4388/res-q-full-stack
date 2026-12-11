"""CPU Surrogate (M10): RFF Ridge approximation of quantum q(x) for PARTIAL state."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from sklearn.kernel_approximation import RBFSampler
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline


class KernelSurrogate:
    """Fast CPU surrogate trained on (Z_band, q_quantum) using Random Fourier Features."""

    def __init__(self, gamma: float = 0.5, n_components: int = 512, alpha: float = 1.0, seed: int = 0) -> None:
        self.pipe = Pipeline(
            [
                ("rff", RBFSampler(gamma=gamma, n_components=n_components, random_state=seed)),
                ("ridge", Ridge(alpha=alpha)),
            ]
        )

    def fit(self, Z_band: np.ndarray, q_quantum: np.ndarray) -> KernelSurrogate:
        self.pipe.fit(Z_band, q_quantum)
        return self

    def predict(self, Z_band: np.ndarray) -> np.ndarray:
        return self.pipe.predict(Z_band)

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.pipe, path)

    @classmethod
    def load(cls, path: str | Path) -> KernelSurrogate:
        obj = cls()
        obj.pipe = joblib.load(path)
        return obj
