"""Custom NumPy statevector simulator for RY + RZZ residual-wired quantum circuits.

Uses Qiskit little-endian qubit ordering: qubit 0 is the least-significant bit
of the statevector index. At k = 12 qubits, statevector size is 4,096 complex128
amplitudes, running exact simulation on a laptop in milliseconds.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def apply_ry(psi: np.ndarray, qubit: int, theta: float, n_qubits: int) -> np.ndarray:
    """Apply RY(theta) = [[cos(t/2), -sin(t/2)], [sin(t/2), cos(t/2)]] to `qubit`."""
    c = np.cos(0.5 * theta)
    s = np.sin(0.5 * theta)
    high = 1 << (n_qubits - 1 - qubit)
    low = 1 << qubit
    view = psi.reshape(high, 2, low)
    p0 = view[:, 0, :].copy()
    p1 = view[:, 1, :].copy()
    view[:, 0, :] = c * p0 - s * p1
    view[:, 1, :] = s * p0 + c * p1
    return psi


def apply_rzz(
    psi: np.ndarray,
    q0: int,
    q1: int,
    theta: float,
    n_qubits: int,
) -> np.ndarray:
    """Apply RZZ(theta) = exp(-i * theta/2 * Z_q0 Z_q1) as a diagonal phase."""
    indices = np.arange(1 << n_qubits, dtype=np.int64)
    b0 = (indices >> q0) & 1
    b1 = (indices >> q1) & 1
    # Z eigenvalue is +1 for |0>, -1 for |1>; Z0*Z1 = +1 if b0==b1 else -1
    zz = np.where(b0 == b1, 1.0, -1.0)
    psi *= np.exp(-0.5j * theta * zz)
    return psi


def pauli_expectations(psi: np.ndarray, n_qubits: int) -> np.ndarray:
    """Compute exact single-qubit <X_i>, <Y_i>, <Z_i> expectations.

    Returns array of shape (n_qubits, 3) with columns [X, Y, Z].
    """
    exp = np.empty((n_qubits, 3), dtype=np.float64)
    for q in range(n_qubits):
        high = 1 << (n_qubits - 1 - q)
        low = 1 << q
        view = psi.reshape(high, 2, low)
        p0 = view[:, 0, :]
        p1 = view[:, 1, :]
        cross = np.sum(np.conj(p0) * p1)
        exp[q, 0] = 2.0 * np.real(cross)  # <X>
        exp[q, 1] = 2.0 * np.imag(cross)  # <Y>
        exp[q, 2] = float(np.sum(np.abs(p0) ** 2 - np.abs(p1) ** 2))  # <Z>
    return exp


class NumpyStatevectorSimulator:
    """Exact and finite-shot statevector simulator for residual-wired RY+RZZ circuits."""

    def __init__(
        self,
        n_qubits: int,
        edges: Sequence[tuple[int, int]],
        layers: int = 2,
    ) -> None:
        self.n_qubits = n_qubits
        self.edges = list(edges)
        self.layers = layers
        self.n_params_per_layer = n_qubits + len(self.edges)
        self.n_params = layers * self.n_params_per_layer
        # Precompute ZZ sign masks for each edge for fast repeated execution
        indices = np.arange(1 << n_qubits, dtype=np.int64)
        self._edge_zz = [
            np.where(((indices >> u) & 1) == ((indices >> v) & 1), 1.0, -1.0)
            for (u, v) in self.edges
        ]

    def simulate_statevector(
        self,
        z: np.ndarray,
        scales: np.ndarray | None = None,
    ) -> np.ndarray:
        """Simulate |psi(z)> for a single latent vector z of shape (n_qubits,)."""
        if scales is None:
            scales = np.ones(self.n_params, dtype=np.float64)
        psi = np.zeros(1 << self.n_qubits, dtype=np.complex128)
        psi[0] = 1.0

        idx = 0
        for _ in range(self.layers):
            for q in range(self.n_qubits):
                apply_ry(psi, q, float(scales[idx] * z[q]), self.n_qubits)
                idx += 1
            for e_i, (u, v) in enumerate(self.edges):
                theta = float(scales[idx] * z[u] * z[v])
                psi *= np.exp(-0.5j * theta * self._edge_zz[e_i])
                idx += 1
        return psi

    def expectations(
        self,
        Z: np.ndarray,
        scales: np.ndarray | None = None,
        shots: int | None = None,
        seed: int | None = None,
    ) -> np.ndarray:
        """Compute (N, n_qubits * 3) Pauli expectations [X, Y, Z] for batch Z of shape (N, k).

        If `shots` is provided, draws binomial counts per basis from exact expectations.
        """
        Z_arr = np.atleast_2d(Z)
        n = Z_arr.shape[0]
        out = np.empty((n, self.n_qubits * 3), dtype=np.float64)
        for i in range(n):
            psi = self.simulate_statevector(Z_arr[i], scales=scales)
            out[i] = pauli_expectations(psi, self.n_qubits).reshape(-1)

        if shots is not None and shots > 0:
            rng = np.random.default_rng(seed)
            probs = np.clip(0.5 * (1.0 + out), 0.0, 1.0)
            counts_plus = rng.binomial(n=shots, p=probs)
            out = 2.0 * (counts_plus / float(shots)) - 1.0
        return out
