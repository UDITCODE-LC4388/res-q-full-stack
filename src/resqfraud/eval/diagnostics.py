"""Circuit and kernel diagnostics D1-D8 (generated from saved run artefacts)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from resqfraud.quantum.circuit import build_qiskit_circuit
from resqfraud.quantum.kernels import classical_kernel_matrix, projected_kernel_matrix
from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator


def compute_diagnostics_d1_to_d8(
    sim: NumpyStatevectorSimulator,
    Z: np.ndarray,
    y: np.ndarray,
    scales: np.ndarray,
    edges: Sequence[tuple[int, int]],
    gamma: float = 0.5,
    out_path: str | Path = "artifacts/diagnostics.json",
) -> dict[str, Any]:
    """Compute D1-D8 diagnostics from real band latents and save to JSON."""
    Z_sub = Z[: min(len(Z), 80)]
    y_sub = y[: min(len(y), 80)]

    # D1: Annotated circuit summary
    qc = build_qiskit_circuit(Z_sub[0], edges=edges, scales=scales, layers=sim.layers)
    d1 = {
        "n_qubits": sim.n_qubits,
        "layers": sim.layers,
        "n_edges": len(edges),
        "edges": [[int(u), int(v)] for u, v in edges],
        "depth": int(qc.depth()),
        "gate_counts": {str(k): int(v) for k, v in qc.count_ops().items()},
    }

    # D2: Gram matrix sorted by class
    order = np.argsort(y_sub)
    Z_ord = Z_sub[order]
    y_ord = y_sub[order]
    E_ord = sim.expectations(Z_ord, scales=scales)
    K_q = projected_kernel_matrix(E_ord, gamma=gamma)
    d2 = {
        "n_samples": len(y_ord),
        "n_fraud": int(np.sum(y_ord)),
        "gram_sorted": np.round(K_q, 4).tolist(),
    }

    # D3: Spectrum vs RBF
    K_rbf = classical_kernel_matrix(Z_ord, kind="rbf", gamma=gamma)
    eig_q = np.sort(np.maximum(np.linalg.eigvalsh(0.5 * (K_q + K_q.T)), 1e-12))[::-1]
    eig_c = np.sort(np.maximum(np.linalg.eigvalsh(0.5 * (K_rbf + K_rbf.T)), 1e-12))[::-1]
    d3 = {
        "eig_quantum": np.round(eig_q, 6).tolist(),
        "eig_rbf": np.round(eig_c, 6).tolist(),
    }

    # D4: Concentration curve across k in {4, 6, 8, 10}
    conc_curve = []
    for k_test in (4, 6, 8, 10):
        if k_test > Z_sub.shape[1]:
            e_test = [(i, (i + 1) % k_test) for i in range(k_test)]
            rng = np.random.default_rng(0)
            z_pad = np.hstack([Z_sub[:30], rng.uniform(0, np.pi, size=(min(30, len(Z_sub)), k_test - Z_sub.shape[1]))])
        else:
            e_test = [(i, (i + 1) % k_test) for i in range(k_test)]
            z_pad = Z_sub[:30, :k_test]
        s_test = NumpyStatevectorSimulator(n_qubits=k_test, edges=e_test, layers=sim.layers)
        K_t = projected_kernel_matrix(s_test.expectations(z_pad), gamma=gamma)
        off = K_t[~np.eye(len(K_t), dtype=bool)]
        conc_curve.append({"k": k_test, "offdiag_var": float(np.var(off))})
    d4 = {"concentration_vs_k": conc_curve}

    # D6: Edge ablation (residual vs ring vs no-edges)
    from resqfraud.quantum.kernels import kernel_target_alignment

    kta_res = kernel_target_alignment(K_q, y_ord)
    sim_ring = NumpyStatevectorSimulator(sim.n_qubits, [(i, (i + 1) % sim.n_qubits) for i in range(sim.n_qubits)], sim.layers)
    kta_ring = kernel_target_alignment(projected_kernel_matrix(sim_ring.expectations(Z_ord), gamma=gamma), y_ord)
    sim_none = NumpyStatevectorSimulator(sim.n_qubits, [], sim.layers)
    kta_none = kernel_target_alignment(projected_kernel_matrix(sim_none.expectations(Z_ord), gamma=gamma), y_ord)
    d6 = {
        "kta_residual_edges": float(kta_res),
        "kta_default_ring": float(kta_ring),
        "kta_no_entanglement": float(kta_none),
    }

    # D8: Meyer-Wallach entanglement measure (average linear entropy of 1-qubit reduced density matrices)
    mw_vals = []
    for z_row in Z_sub[:25]:
        psi = sim.simulate_statevector(z_row, scales=scales)
        purities = []
        for q in range(sim.n_qubits):
            high = 1 << (sim.n_qubits - 1 - q)
            low = 1 << q
            view = psi.reshape(high, 2, low)
            p0 = view[:, 0, :].reshape(-1)
            p1 = view[:, 1, :].reshape(-1)
            rho00 = float(np.sum(np.abs(p0) ** 2))
            rho11 = float(np.sum(np.abs(p1) ** 2))
            rho01 = np.sum(p0 * np.conj(p1))
            purity = rho00 ** 2 + rho11 ** 2 + 2.0 * float(np.abs(rho01) ** 2)
            purities.append(purity)
        mw = 2.0 * (1.0 - float(np.mean(purities)))
        mw_vals.append(mw)
    d8 = {
        "meyer_wallach_mean": float(np.mean(mw_vals)),
        "meyer_wallach_std": float(np.std(mw_vals)),
    }

    payload = {"d1_circuit": d1, "d2_gram": d2, "d3_spectrum": d3, "d4_concentration": d4, "d6_edge_ablation": d6, "d8_entanglement": d8}
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return payload
