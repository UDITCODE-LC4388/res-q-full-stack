"""Quantum and classical kernels, PSD repair, and KTA scale optimisation."""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize
from sklearn.metrics.pairwise import polynomial_kernel, rbf_kernel

from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator


def repair_psd(K: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    """Clip negative eigenvalues of a symmetric Gram matrix (finite-shot PSD repair)."""
    K_sym = 0.5 * (K + K.T)
    eigvals, eigvecs = np.linalg.eigh(K_sym)
    eigvals_clipped = np.maximum(eigvals, eps)
    return (eigvecs * eigvals_clipped) @ eigvecs.T


def projected_kernel_matrix(
    E1: np.ndarray,
    E2: np.ndarray | None = None,
    gamma: float = 0.5,
) -> np.ndarray:
    """Compute projected quantum kernel:
    k(x, x') = exp(-gamma * 0.5 * sum_{i, P in {X,Y,Z}} (<P_i>(x) - <P_i>(x'))^2).

    E1: (N, 3k) Pauli expectation matrix.
    E2: (M, 3k) Pauli expectation matrix (defaults to E1).
    """
    if E2 is None:
        E2 = E1
    sq1 = np.sum(E1 ** 2, axis=1, keepdims=True)
    sq2 = np.sum(E2 ** 2, axis=1, keepdims=True).T
    dist2 = np.maximum(0.0, sq1 + sq2 - 2.0 * (E1 @ E2.T))
    return np.exp(-gamma * 0.5 * dist2)


def fidelity_kernel_matrix(
    S1: np.ndarray,
    S2: np.ndarray | None = None,
) -> np.ndarray:
    """Compute fidelity quantum kernel |<psi(x)|psi(x')>|^2 from statevectors."""
    if S2 is None:
        S2 = S1
    overlaps = S1 @ np.conj(S2).T
    return np.real(overlaps * np.conj(overlaps))


def classical_kernel_matrix(
    X1: np.ndarray,
    X2: np.ndarray | None = None,
    kind: str = "rbf",
    gamma: float | None = None,
    degree: int = 3,
) -> np.ndarray:
    """Compute classical RBF or polynomial kernel matrix."""
    if kind == "rbf":
        return rbf_kernel(X1, X2, gamma=gamma)
    if kind == "poly":
        return polynomial_kernel(X1, X2, degree=degree, gamma=gamma)
    raise ValueError(f"Unknown classical kernel kind: {kind}")


def kernel_target_alignment(
    K: np.ndarray,
    y: np.ndarray,
    class_balanced: bool = True,
) -> float:
    """Compute centered/class-balanced Kernel-Target Alignment (KTA)."""
    y_bin = np.where(y > 0, 1.0, -1.0)
    if class_balanced:
        n_pos = max(1.0, float(np.sum(y_bin > 0)))
        n_neg = max(1.0, float(np.sum(y_bin < 0)))
        w = np.where(y_bin > 0, 1.0 / n_pos, -1.0 / n_neg)
    else:
        w = y_bin
    T = np.outer(w, w)
    num = float(np.sum(K * T))
    denom = float(np.linalg.norm(K, "fro") * np.linalg.norm(T, "fro"))
    return num / max(denom, 1e-12)


def optimize_circuit_scales(
    sim: NumpyStatevectorSimulator,
    Z_train: np.ndarray,
    y_train: np.ndarray,
    gamma: float = 0.5,
    maxiter: int = 40,
    reg_l2: float = 1e-2,
    seed: int = 0,
) -> np.ndarray:
    """Fit trainable circuit scales L*(k + |E|) by maximizing class-balanced KTA."""
    rng = np.random.default_rng(seed)
    init_scales = np.ones(sim.n_params, dtype=np.float64) + rng.normal(0.0, 0.05, size=sim.n_params)

    # Subsample balanced batch if Z_train is large so optimization stays fast
    pos_idx = np.where(y_train > 0)[0]
    neg_idx = np.where(y_train == 0)[0]
    if len(Z_train) > 160 and len(pos_idx) > 0:
        n_pos_take = min(len(pos_idx), 60)
        n_neg_take = min(len(neg_idx), 100)
        sel = np.concatenate([
            rng.choice(pos_idx, size=n_pos_take, replace=False),
            rng.choice(neg_idx, size=n_neg_take, replace=False),
        ])
        Z_sub = Z_train[sel]
        y_sub = y_train[sel]
    else:
        Z_sub = Z_train
        y_sub = y_train

    def loss_fn(scales: np.ndarray) -> float:
        E = sim.expectations(Z_sub, scales=scales)
        K = projected_kernel_matrix(E, gamma=gamma)
        kta = kernel_target_alignment(K, y_sub, class_balanced=True)
        penalty = reg_l2 * float(np.mean((scales - 1.0) ** 2))
        return -kta + penalty

    res = minimize(
        loss_fn,
        init_scales,
        method="COBYLA",
        options={"maxiter": maxiter, "rhobeg": 0.2},
    )
    return res.x
