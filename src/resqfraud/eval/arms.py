"""Matched-budget six-arm evaluation harness (Arms A to F)."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

from resqfraud.classical.band import BandRouter
from resqfraud.classical.calibrate import IsotonicCalibrator
from resqfraud.classical.gbdt import ClassicalGBDTFront
from resqfraud.encoder.supcon import FraudAwareEncoder, PCALatentEncoder
from resqfraud.eval.metrics import compute_all_metrics
from resqfraud.head.fusion import FusionModel, logit
from resqfraud.head.svm_head import PrecomputedKernelSVM
from resqfraud.quantum.kernels import (
    classical_kernel_matrix,
    fidelity_kernel_matrix,
    optimize_circuit_scales,
    projected_kernel_matrix,
    repair_psd,
)
from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator
from resqfraud.topology.edge_select import discover_residual_edges


def _tune_classical_kernel_svm(
    Z_tr: np.ndarray,
    y_tr: np.ndarray,
    Z_va: np.ndarray,
    y_va: np.ndarray,
    seed: int = 0,
) -> tuple[PrecomputedKernelSVM, np.ndarray, np.ndarray, str, float]:
    """Arm C control: tune RBF and Poly kernels on validation PR-AUC."""
    best_ap = -1.0
    best_svm = None
    best_K_tr = None
    best_K_va = None
    best_kind = "rbf"
    best_gamma = 0.5

    for kind in ("rbf", "poly"):
        gammas = (0.05, 0.1, 0.5, 1.0) if kind == "rbf" else (0.01, 0.05)
        for gamma in gammas:
            K_tr = repair_psd(classical_kernel_matrix(Z_tr, kind=kind, gamma=gamma))
            K_va = classical_kernel_matrix(Z_va, Z_tr, kind=kind, gamma=gamma)
            svm = PrecomputedKernelSVM(seed=seed).fit(K_tr, y_tr)
            q_va = svm.predict_q(K_va)
            ap = float(average_precision_score(y_va, q_va)) if np.sum(y_va) > 0 else 0.0
            if ap > best_ap:
                best_ap = ap
                best_svm = svm
                best_K_tr = K_tr
                best_K_va = K_va
                best_kind = kind
                best_gamma = gamma

    assert best_svm is not None and best_K_tr is not None and best_K_va is not None
    return best_svm, best_K_tr, best_K_va, best_kind, best_gamma


def run_six_arms_seed(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    t_tr: np.ndarray,
    X_va: np.ndarray,
    y_va: np.ndarray,
    X_te: np.ndarray,
    y_te: np.ndarray,
    dataset_name: str,
    seed: int,
    B_pct: float = 2.0,
    k: int = 8,
    layers: int = 2,
    shots: int = 4096,
    noise_p: float = 0.0,
    audit_state: str = "PASS",
    max_band_train: int = 400,
) -> list[dict[str, Any]]:
    """Run matched-budget Arms A-F for a single seed on fixed splits."""
    rows: list[dict[str, Any]] = []

    def _record(arm: str, metrics: dict[str, float], n_band: int, n_fraud_band: int, circs: int, dt: float) -> None:
        for m_name, val in metrics.items():
            rows.append(
                {
                    "dataset": dataset_name,
                    "arm": arm,
                    "seed": seed,
                    "B": B_pct,
                    "k": k,
                    "L": layers,
                    "shots": shots,
                    "noise": noise_p,
                    "metric": m_name,
                    "value": float(val),
                    "n_band": n_band,
                    "n_fraud_band": n_fraud_band,
                    "circuit_executions": circs,
                    "wall_clock_s": dt,
                }
            )

    # --- Arm A: GBDT alone on full data (classical ceiling) ---
    t0 = time.perf_counter()
    gbdt = ClassicalGBDTFront(backend="histgb", seed=seed)
    n_trials_arm = 0 if len(X_tr) > 300_000 else 15
    n_oof_arm = 2 if len(X_tr) > 300_000 else 5
    oof_raw = gbdt.fit(X_tr, y_tr, t_tr, X_va, y_va, n_trials=n_trials_arm, n_oof_blocks=n_oof_arm)
    raw_va = gbdt.predict_proba(X_va)
    raw_te = gbdt.predict_proba(X_te)

    cal = IsotonicCalibrator().fit(raw_va, y_va)
    p_c_va = cal.transform(raw_va)
    p_c_te = cal.transform(raw_te)
    p_c_tr = cal.transform(np.where(np.isnan(oof_raw), gbdt.predict_proba(X_tr), oof_raw))

    router = BandRouter().fit(p_c_va, y_va, B_pct=B_pct)
    assert router.spec is not None
    tau_alert = router.spec.tau_alert
    dt_a = time.perf_counter() - t0

    m_a = compute_all_metrics(y_te, np.asarray(logit(p_c_te)), p_c_te, tau_alert)
    in_tr = router.in_band_mask(p_c_tr)
    in_va = router.in_band_mask(p_c_va)
    in_te = router.in_band_mask(p_c_te)
    n_band_te = int(np.sum(in_te))
    n_fraud_te = int(np.sum(y_te[in_te]))
    _record("A", m_a, n_band_te, n_fraud_te, 0, dt_a)

    # Prepare matched band subsets
    idx_tr_band = np.where(in_tr)[0]
    if len(idx_tr_band) > max_band_train:
        rng = np.random.default_rng(seed)
        pos_b = idx_tr_band[y_tr[idx_tr_band] == 1]
        neg_b = idx_tr_band[y_tr[idx_tr_band] == 0]
        n_pos_take = min(len(pos_b), max_band_train // 2)
        n_neg_take = min(len(neg_b), max_band_train - n_pos_take)
        pos_sel = rng.choice(pos_b, size=n_pos_take, replace=False) if n_pos_take > 0 else np.empty(0, dtype=int)
        neg_sel = rng.choice(neg_b, size=n_neg_take, replace=False) if n_neg_take > 0 else np.empty(0, dtype=int)
        idx_tr_band = np.sort(np.concatenate([pos_sel, neg_sel]))

    X_b_tr, y_b_tr, p_b_tr = X_tr[idx_tr_band], y_tr[idx_tr_band], p_c_tr[idx_tr_band]
    X_b_va, y_b_va = X_va[in_va], y_va[in_va]
    X_b_te = X_te[in_te]

    # Encoders: PCA (Arm D) and SupCon Fraud-Aware (Arms B, C, E, F)
    pca_enc = PCALatentEncoder(k=k).fit(X_b_tr, y_b_tr)
    Z_pca_tr = pca_enc.transform(X_b_tr)
    Z_pca_va = pca_enc.transform(X_b_va)
    Z_pca_te = pca_enc.transform(X_b_te)

    sup_enc = FraudAwareEncoder(k=k).fit(X_b_tr, y_b_tr, epochs=25, seed=seed)
    Z_sup_tr = sup_enc.transform(X_b_tr)
    Z_sup_va = sup_enc.transform(X_b_va)
    Z_sup_te = sup_enc.transform(X_b_te)

    # --- Arm B: Classical logistic model at quantum budget (same N, k) ---
    t0 = time.perf_counter()
    lr = LogisticRegression(class_weight="balanced", max_iter=500, random_state=seed)
    lr.fit(Z_sup_tr, y_b_tr)
    q_b_va = np.asarray(logit(lr.predict_proba(Z_sup_va)[:, 1]))
    q_b_te = np.asarray(logit(lr.predict_proba(Z_sup_te)[:, 1]))
    fus_b = FusionModel().fit(p_c_va, q_b_va, in_va, y_va)
    s_b = fus_b.score(p_c_te, q_b_te, in_te, audit_state="PASS")
    _record("B", compute_all_metrics(y_te, s_b, p_c_te, tau_alert), n_band_te, n_fraud_te, 0, time.perf_counter() - t0)

    # --- Arm C: GBDT + tuned classical kernel on the band (key control) ---
    t0 = time.perf_counter()
    svm_c, _, _, c_kind, c_gamma = _tune_classical_kernel_svm(Z_sup_tr, y_b_tr, Z_sup_va, y_b_va, seed=seed)
    K_c_te = classical_kernel_matrix(Z_sup_te, Z_sup_tr, kind=c_kind, gamma=c_gamma)
    K_c_va = classical_kernel_matrix(Z_sup_va, Z_sup_tr, kind=c_kind, gamma=c_gamma)
    q_c_va = svm_c.predict_q(K_c_va)
    q_c_te = svm_c.predict_q(K_c_te)
    fus_c = FusionModel().fit(p_c_va, q_c_va, in_va, y_va)
    s_c = fus_c.score(p_c_te, q_c_te, in_te, audit_state="PASS")
    _record("C", compute_all_metrics(y_te, s_c, p_c_te, tau_alert), n_band_te, n_fraud_te, 0, time.perf_counter() - t0)

    # Default ZZ ring topology for Arms D and E
    zz_edges = [(i, (i + 1) % k) for i in range(k)]

    # --- Arm D: QSVM default ZZ topology + PCA latents + fidelity kernel ---
    t0 = time.perf_counter()
    sim_d = NumpyStatevectorSimulator(n_qubits=k, edges=zz_edges, layers=layers)
    S_d_tr = np.stack([sim_d.simulate_statevector(z) for z in Z_pca_tr])
    S_d_va = np.stack([sim_d.simulate_statevector(z) for z in Z_pca_va])
    S_d_te = np.stack([sim_d.simulate_statevector(z) for z in Z_pca_te])
    K_d_tr = repair_psd(fidelity_kernel_matrix(S_d_tr))
    K_d_va = fidelity_kernel_matrix(S_d_va, S_d_tr)
    K_d_te = fidelity_kernel_matrix(S_d_te, S_d_tr)
    svm_d = PrecomputedKernelSVM(seed=seed).fit(K_d_tr, y_b_tr)
    fus_d = FusionModel().fit(p_c_va, svm_d.predict_q(K_d_va), in_va, y_va)
    s_d = fus_d.score(p_c_te, svm_d.predict_q(K_d_te), in_te, audit_state="PASS")
    circs_d = len(Z_pca_tr) ** 2 + (len(Z_pca_va) + len(Z_pca_te)) * len(Z_pca_tr)
    _record("D", compute_all_metrics(y_te, s_d, p_c_te, tau_alert), n_band_te, n_fraud_te, circs_d, time.perf_counter() - t0)

    # --- Arm E: QSVM default ZZ topology + Fraud-aware SupCon latents + fidelity kernel ---
    t0 = time.perf_counter()
    S_e_tr = np.stack([sim_d.simulate_statevector(z) for z in Z_sup_tr])
    S_e_va = np.stack([sim_d.simulate_statevector(z) for z in Z_sup_va])
    S_e_te = np.stack([sim_d.simulate_statevector(z) for z in Z_sup_te])
    K_e_tr = repair_psd(fidelity_kernel_matrix(S_e_tr))
    K_e_va = fidelity_kernel_matrix(S_e_va, S_e_tr)
    K_e_te = fidelity_kernel_matrix(S_e_te, S_e_tr)
    svm_e = PrecomputedKernelSVM(seed=seed).fit(K_e_tr, y_b_tr)
    fus_e = FusionModel().fit(p_c_va, svm_e.predict_q(K_e_va), in_va, y_va)
    s_e = fus_e.score(p_c_te, svm_e.predict_q(K_e_te), in_te, audit_state="PASS")
    _record("E", compute_all_metrics(y_te, s_e, p_c_te, tau_alert), n_band_te, n_fraud_te, circs_d, time.perf_counter() - t0)

    # --- Arm F: Residual topology + projected kernel + audit gate ---
    t0 = time.perf_counter()
    res_tr = y_b_tr.astype(np.float64) - p_b_tr
    res_edges, _ = discover_residual_edges(Z_sup_tr, res_tr, seed=seed)
    sim_f = NumpyStatevectorSimulator(n_qubits=k, edges=res_edges, layers=layers)
    scales_f = optimize_circuit_scales(sim_f, Z_sup_tr, y_b_tr, gamma=0.5, maxiter=25, seed=seed)
    E_f_tr = sim_f.expectations(Z_sup_tr, scales=scales_f, shots=shots, seed=seed)
    E_f_va = sim_f.expectations(Z_sup_va, scales=scales_f, shots=shots, seed=seed + 1)
    E_f_te = sim_f.expectations(Z_sup_te, scales=scales_f, shots=shots, seed=seed + 2)
    K_f_tr = repair_psd(projected_kernel_matrix(E_f_tr, gamma=0.5))
    K_f_va = projected_kernel_matrix(E_f_va, E_f_tr, gamma=0.5)
    K_f_te = projected_kernel_matrix(E_f_te, E_f_tr, gamma=0.5)
    svm_f = PrecomputedKernelSVM(seed=seed).fit(K_f_tr, y_b_tr)
    fus_f = FusionModel().fit(p_c_va, svm_f.predict_q(K_f_va), in_va, y_va)
    s_f = fus_f.score(p_c_te, svm_f.predict_q(K_f_te), in_te, audit_state=audit_state)
    circs_f = 3 * (len(Z_sup_tr) + len(Z_sup_va) + len(Z_sup_te))
    _record("F", compute_all_metrics(y_te, s_f, p_c_te, tau_alert), n_band_te, n_fraud_te, circs_f, time.perf_counter() - t0)

    return rows
