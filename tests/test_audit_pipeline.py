"""Tests for Advantage Audit A1-A6 and Verdict State Machine."""

from __future__ import annotations

import numpy as np

from resqfraud.audit.a1_concentration import run_a1_concentration
from resqfraud.audit.a2_geometric_difference import run_a2_geometric_difference
from resqfraud.audit.a5_positive_control import run_a5_positive_control
from resqfraud.audit.verdict import compute_verdict
from resqfraud.quantum.kernels import classical_kernel_matrix, projected_kernel_matrix
from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator


def test_a1_a2_a5_positive_control_and_verdict() -> None:
    rng = np.random.default_rng(11)
    k = 4
    edges = [(0, 1), (1, 2), (2, 3), (0, 3)]
    sim = NumpyStatevectorSimulator(n_qubits=k, edges=edges, layers=2)
    Z = rng.uniform(0.0, np.pi, size=(36, k))
    E = sim.expectations(Z)

    K_Q = projected_kernel_matrix(E, gamma=0.5)
    K_rbf = classical_kernel_matrix(Z, kind="rbf", gamma=0.5)
    K_poly = classical_kernel_matrix(Z, kind="poly", degree=3, gamma=0.1)

    a1 = run_a1_concentration(K_Q, K_rbf, {"min_offdiag_var_floor": 1e-5, "min_offdiag_var_ratio_vs_rbf": 0.05, "min_effective_rank_ratio": 0.1})
    assert a1["passed"] is True

    a2 = run_a2_geometric_difference(K_Q, K_rbf, K_poly, {"lambda_reg": 1e-3, "min_g_cq_abs": 1.0, "min_g_cq_vs_null_ratio": 0.5})
    assert "g_q_vs_rbf" in a2 and "g_classical_null" in a2

    a5 = run_a5_positive_control(K_Q, K_rbf, {"min_svm_prauc_margin": 0.01}, seed=0)
    assert "margin" in a5

    # Verify verdict state machine transitions
    v_pass = compute_verdict(
        {"passed": True},
        {"passed": True},
        {"passed": True},
        {"passed_exclusivity": True},
        {"passed": True},
        {"stable": True},
    )
    assert v_pass.state == "PASS"

    v_partial = compute_verdict(
        {"passed": True},
        {"passed": True},
        {"passed": True},
        {"passed_exclusivity": False},
        {"passed": True},
        {"stable": True},
    )
    assert v_partial.state == "PARTIAL"

    v_fail = compute_verdict(
        {"passed": True},
        {"passed": True},
        {"passed": True},
        {"passed_exclusivity": True},
        {"passed": False},
        {"stable": True},
    )
    assert v_fail.state == "FAIL"
    assert v_fail.audit_invalid is True
