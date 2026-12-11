"""Parity tests between custom NumPy statevector simulator and Qiskit Aer."""

from __future__ import annotations

import numpy as np

from resqfraud.quantum.circuit import aer_expectations, aer_statevector
from resqfraud.quantum.kernels import (
    fidelity_kernel_matrix,
    projected_kernel_matrix,
    repair_psd,
)
from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator, pauli_expectations


def test_numpy_vs_aer_statevector_parity() -> None:
    """Gate G2: custom numpy statevector must match Qiskit Aer within 1e-10."""
    rng = np.random.default_rng(123)
    for k in (4, 6, 8):
        edges = [(i, (i + 1) % k) for i in range(k)]
        layers = 2
        sim = NumpyStatevectorSimulator(n_qubits=k, edges=edges, layers=layers)
        for _ in range(3):
            z = rng.uniform(0.0, np.pi, size=k)
            scales = rng.uniform(0.5, 1.5, size=sim.n_params)
            psi_np = sim.simulate_statevector(z, scales=scales)
            psi_aer = aer_statevector(z, edges=edges, scales=scales, layers=layers)
            np.testing.assert_allclose(psi_np, psi_aer, atol=1e-10)

            exp_np = pauli_expectations(psi_np, k).reshape(1, -1)
            exp_aer = aer_expectations(z.reshape(1, -1), edges=edges, scales=scales, layers=layers)
            np.testing.assert_allclose(exp_np, exp_aer, atol=1e-10)


def test_l1_z_expectation_independent_of_entanglement() -> None:
    """Reality check 3: at L=1, RZZ is diagonal so <Z_i> == cos(w_i * z_i)."""
    rng = np.random.default_rng(7)
    k = 5
    edges = [(0, 1), (1, 2), (2, 3), (3, 4)]
    sim = NumpyStatevectorSimulator(n_qubits=k, edges=edges, layers=1)
    z = rng.uniform(0.0, np.pi, size=k)
    scales = rng.uniform(0.4, 1.8, size=sim.n_params)
    exp = sim.expectations(z.reshape(1, -1), scales=scales).reshape(k, 3)
    expected_z = np.cos(scales[:k] * z)
    np.testing.assert_allclose(exp[:, 2], expected_z, atol=1e-12)


def test_projected_kernel_and_psd_repair() -> None:
    rng = np.random.default_rng(99)
    edges = [(0, 1), (1, 2), (2, 3)]
    sim = NumpyStatevectorSimulator(n_qubits=4, edges=edges, layers=2)
    Z = rng.uniform(0.0, np.pi, size=(12, 4))
    E_shots = sim.expectations(Z, shots=256, seed=0)
    K = projected_kernel_matrix(E_shots, gamma=0.5)
    K_psd = repair_psd(K)
    eigvals = np.linalg.eigvalsh(K_psd)
    assert np.all(eigvals > 0.0)


def test_fidelity_kernel_symmetry_and_diag() -> None:
    rng = np.random.default_rng(5)
    edges = [(0, 1), (2, 3)]
    sim = NumpyStatevectorSimulator(n_qubits=4, edges=edges, layers=2)
    Z = rng.uniform(0.0, np.pi, size=(6, 4))
    S = np.stack([sim.simulate_statevector(z) for z in Z])
    K = fidelity_kernel_matrix(S)
    np.testing.assert_allclose(np.diag(K), np.ones(6), atol=1e-12)
    np.testing.assert_allclose(K, K.T, atol=1e-12)
