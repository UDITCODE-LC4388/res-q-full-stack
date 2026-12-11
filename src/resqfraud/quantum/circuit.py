"""Qiskit circuit builder and Qiskit Aer backend for parity and noise-model runs."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import SparsePauliOp, Statevector
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error


def build_qiskit_circuit(
    z: np.ndarray,
    edges: Sequence[tuple[int, int]],
    scales: np.ndarray | None = None,
    layers: int = 2,
) -> QuantumCircuit:
    """Build Qiskit QuantumCircuit matching NumpyStatevectorSimulator."""
    n_qubits = len(z)
    n_params = layers * (n_qubits + len(edges))
    if scales is None:
        scales = np.ones(n_params, dtype=np.float64)

    qc = QuantumCircuit(n_qubits)
    idx = 0
    for _ in range(layers):
        for q in range(n_qubits):
            qc.ry(float(scales[idx] * z[q]), q)
            idx += 1
        for u, v in edges:
            qc.rzz(float(scales[idx] * z[u] * z[v]), u, v)
            idx += 1
    return qc


def aer_statevector(
    z: np.ndarray,
    edges: Sequence[tuple[int, int]],
    scales: np.ndarray | None = None,
    layers: int = 2,
) -> np.ndarray:
    """Return exact statevector from Qiskit Statevector/Aer for parity checks."""
    qc = build_qiskit_circuit(z, edges, scales=scales, layers=layers)
    return np.asarray(Statevector.from_instruction(qc).data, dtype=np.complex128)


def _pauli_observables(n_qubits: int) -> list[SparsePauliOp]:
    """Single-qubit X, Y, Z observables in Qiskit little-endian label order."""
    obs = []
    for q in range(n_qubits):
        for p in ("X", "Y", "Z"):
            label = ["I"] * n_qubits
            label[n_qubits - 1 - q] = p
            obs.append(SparsePauliOp("".join(label)))
    return obs


def aer_expectations(
    Z: np.ndarray,
    edges: Sequence[tuple[int, int]],
    scales: np.ndarray | None = None,
    layers: int = 2,
    noise_p: float = 0.0,
    shots: int | None = None,
    seed: int = 0,
) -> np.ndarray:
    """Compute Pauli expectations using Qiskit Aer (supports depolarising noise)."""
    Z_arr = np.atleast_2d(Z)
    n, n_qubits = Z_arr.shape
    obs = _pauli_observables(n_qubits)

    noise_model = None
    method = "statevector"
    if noise_p > 0.0:
        method = "density_matrix"
        noise_model = NoiseModel()
        err_1q = depolarizing_error(noise_p, 1)
        err_2q = depolarizing_error(min(1.0, 2.0 * noise_p), 2)
        noise_model.add_all_qubit_quantum_error(err_1q, ["ry"])
        noise_model.add_all_qubit_quantum_error(err_2q, ["rzz"])

    sim = AerSimulator(method=method, noise_model=noise_model, seed_simulator=seed)
    out = np.empty((n, n_qubits * 3), dtype=np.float64)

    for i in range(n):
        qc = build_qiskit_circuit(Z_arr[i], edges, scales=scales, layers=layers)
        if noise_p == 0.0 and shots is None:
            sv = Statevector.from_instruction(qc)
            out[i] = [float(np.real(sv.expectation_value(op))) for op in obs]
        else:
            qc_dm = qc.copy()
            if method == "density_matrix":
                qc_dm.save_density_matrix()
                res = sim.run(qc_dm, shots=shots or 4096).result()
                dm = res.data(0)["density_matrix"]
                vals = np.array([float(np.real(dm.expectation_value(op))) for op in obs])
            else:
                qc_dm.save_statevector()
                res = sim.run(qc_dm).result()
                sv = res.get_statevector(qc_dm)
                vals = np.array([float(np.real(sv.expectation_value(op))) for op in obs])

            if shots is not None and shots > 0:
                rng = np.random.default_rng(seed + i)
                probs = np.clip(0.5 * (1.0 + vals), 0.0, 1.0)
                counts = rng.binomial(n=shots, p=probs)
                vals = 2.0 * (counts / float(shots)) - 1.0
            out[i] = vals
    return out
