"""A6 Shot & Noise Sensitivity: re-run A1/A3 diagnostics across shots and depolarising p."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from resqfraud.audit.a1_concentration import gram_concentration_metrics
from resqfraud.quantum.circuit import aer_expectations
from resqfraud.quantum.kernels import kernel_target_alignment, projected_kernel_matrix
from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator


def run_a6_noise_sensitivity(
    sim: NumpyStatevectorSimulator,
    Z_sub: np.ndarray,
    y_sub: np.ndarray,
    scales: np.ndarray,
    thresholds: dict,
    shot_sweep: Sequence[int] = (256, 1024, 4096),
    noise_sweep: Sequence[float] = (0.0, 0.001, 0.005, 0.01),
    gamma: float = 0.5,
    seed: int = 0,
) -> dict:
    """Evaluate KTA & Gram concentration under finite shots and Aer depolarising noise."""
    E_ideal = sim.expectations(Z_sub, scales=scales)
    K_ideal = projected_kernel_matrix(E_ideal, gamma=gamma)
    kta_ideal = kernel_target_alignment(K_ideal, y_sub, class_balanced=True)

    shot_results = []
    for s in shot_sweep:
        E_s = sim.expectations(Z_sub, scales=scales, shots=int(s), seed=seed)
        K_s = projected_kernel_matrix(E_s, gamma=gamma)
        kta_s = kernel_target_alignment(K_s, y_sub, class_balanced=True)
        conc = gram_concentration_metrics(K_s)
        shot_results.append({"shots": int(s), "kta": float(kta_s), **conc})

    noise_results = []
    use_aer = sim.n_qubits <= 10
    for p in noise_sweep:
        if use_aer and p > 0.0:
            E_p = aer_expectations(
                Z_sub,
                edges=sim.edges,
                scales=scales,
                layers=sim.layers,
                noise_p=float(p),
                shots=1024,
                seed=seed,
            )
        else:
            E_p = sim.expectations(Z_sub, scales=scales, shots=1024, seed=seed)
        K_p = projected_kernel_matrix(E_p, gamma=gamma)
        kta_p = kernel_target_alignment(K_p, y_sub, class_balanced=True)
        conc = gram_concentration_metrics(K_p)
        noise_results.append({"noise_p": float(p), "kta": float(kta_p), **conc})

    kta_1024 = next((r["kta"] for r in shot_results if r["shots"] == 1024), kta_ideal)
    kta_p005 = next((r["kta"] for r in noise_results if abs(r["noise_p"] - 0.005) < 1e-6), kta_ideal)

    drop_shots = max(0.0, kta_ideal - kta_1024)
    drop_noise = max(0.0, kta_ideal - kta_p005)
    stable = (
        drop_shots <= thresholds.get("max_kta_drop_at_1024_shots", 0.15)
        and drop_noise <= thresholds.get("max_kta_drop_at_p005_noise", 0.20)
    )
    return {
        "stable": bool(stable),
        "kta_ideal": float(kta_ideal),
        "drop_at_1024_shots": float(drop_shots),
        "drop_at_p005_noise": float(drop_noise),
        "shot_sweep": shot_results,
        "noise_sweep": noise_results,
    }
