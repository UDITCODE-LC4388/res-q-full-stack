"""End-to-end orchestrator for train, audit, eval (Arms A-F), and report."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from resqfraud.audit.a1_concentration import run_a1_concentration
from resqfraud.audit.a2_geometric_difference import run_a2_geometric_difference
from resqfraud.audit.a3_alignment import run_a3_alignment
from resqfraud.audit.a4_surrogate import run_a4_surrogate
from resqfraud.audit.a5_positive_control import run_a5_positive_control
from resqfraud.audit.a6_noise import run_a6_noise_sensitivity
from resqfraud.audit.report import generate_audit_html
from resqfraud.audit.verdict import compute_verdict, save_audit_json
from resqfraud.classical.autoencoder import train_autoencoder
from resqfraud.classical.band import BandRouter, sweep_band_coverage
from resqfraud.classical.calibrate import IsotonicCalibrator
from resqfraud.classical.gbdt import ClassicalGBDTFront
from resqfraud.config import load_audit_thresholds, load_config
from resqfraud.data.loaders import load_ieee_cis, load_ulb, write_dataset_card
from resqfraud.data.splits import fit_train_only_scaler, time_ordered_split
from resqfraud.encoder.supcon import FraudAwareEncoder
from resqfraud.eval.arms import run_six_arms_seed
from resqfraud.eval.diagnostics import compute_diagnostics_d1_to_d8
from resqfraud.eval.stats import paired_bootstrap_ci, wilcoxon_holm_comparison
from resqfraud.head.fusion import FusionModel, logit
from resqfraud.head.svm_head import PrecomputedKernelSVM
from resqfraud.quantum.kernels import (
    classical_kernel_matrix,
    optimize_circuit_scales,
    projected_kernel_matrix,
    repair_psd,
)
from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator
from resqfraud.topology.edge_select import discover_residual_edges, save_edges_json


def _stratified_subsample_indices(y: np.ndarray, max_n: int, seed: int) -> np.ndarray:
    """Return stratified indices of size <= max_n preserving both classes."""
    if len(y) <= max_n:
        return np.arange(len(y))
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    n_pos = min(len(pos), max_n // 2)
    n_neg = min(len(neg), max_n - n_pos)
    pos_sel = rng.choice(pos, size=n_pos, replace=False) if n_pos > 0 else np.empty(0, dtype=int)
    neg_sel = rng.choice(neg, size=n_neg, replace=False) if n_neg > 0 else np.empty(0, dtype=int)
    return np.sort(np.concatenate([pos_sel, neg_sel]))


def _load_bundle(dataset_name: str, raw_dir: str):
    if dataset_name == "ulb":
        return load_ulb(raw_dir)
    if dataset_name == "ieee_cis":
        return load_ieee_cis(raw_dir)
    raise ValueError(f"Unknown dataset: {dataset_name}")


def run_train_and_audit(config_path: str = "configs/default.yaml", dataset: str | None = None) -> dict[str, Any]:
    """Run P1-P4: data split, AE+GBDT+calibration, band sweep, encoder, topology, and Audit A1-A6."""
    cfg = load_config(config_path)
    thresholds = load_audit_thresholds(cfg["audit"]["thresholds_file"])
    ds_name = dataset or cfg["data"]["primary"]
    bundle = _load_bundle(ds_name, cfg["data"]["raw_dir"])

    split = time_ordered_split(
        bundle.df,
        time_col=bundle.time_col,
        label_col=bundle.label_col,
        train_frac=cfg["data"]["split"]["train"],
        val_frac=cfg["data"]["split"]["val"],
        test_frac=cfg["data"]["split"]["test"],
        purge_gap_s=cfg["data"]["purge_gap_s"],
    )

    artifacts_dir = Path("artifacts")
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    write_dataset_card(
        bundle,
        {
            "train_rows": len(split.train_idx),
            "val_rows": len(split.val_idx),
            "test_rows": len(split.test_idx),
            "n_train_fraud": split.n_train_fraud,
            "n_val_fraud": split.n_val_fraud,
            "n_test_fraud": split.n_test_fraud,
            "split_hash": split.split_hash,
        },
        artifacts_dir / f"dataset_card_{ds_name}.json",
    )

    print(f"[1/7] Loaded {ds_name}: {len(bundle.df)} rows, {split.n_train_fraud}/{split.n_val_fraud}/{split.n_test_fraud} frauds", flush=True)
    X_all = bundle.df[bundle.feature_cols].to_numpy(dtype=np.float32)
    y_all = bundle.df[bundle.label_col].to_numpy(dtype=int)
    t_all = bundle.df[bundle.time_col].to_numpy(dtype=np.float64)
    del bundle  # Free DataFrame memory before scaling & model training

    X_tr_raw, y_tr, t_tr = X_all[split.train_idx], y_all[split.train_idx], t_all[split.train_idx]
    X_va_raw, y_va = X_all[split.val_idx], y_all[split.val_idx]
    X_te_raw, y_te = X_all[split.test_idx], y_all[split.test_idx]

    _, X_tr_s, X_va_s, X_te_s = fit_train_only_scaler(X_tr_raw, X_va_raw, X_te_raw)
    assert X_te_s is not None

    ae_cfg = cfg["classical"]["autoencoder"]
    ae = train_autoencoder(
        X_tr_s,
        y_tr,
        hidden_dims=ae_cfg["hidden_dims"],
        epochs=ae_cfg["epochs"],
        batch_size=ae_cfg["batch_size"],
        lr=ae_cfg["lr"],
        seed=cfg["seeds"][0],
    )
    e_tr = ae.reconstruction_error(X_tr_s).reshape(-1, 1)
    e_va = ae.reconstruction_error(X_va_s).reshape(-1, 1)
    e_te = ae.reconstruction_error(X_te_s).reshape(-1, 1)

    X_tr_aug = np.hstack([X_tr_s, e_tr])
    X_va_aug = np.hstack([X_va_s, e_va])
    X_te_aug = np.hstack([X_te_s, e_te])

    print("[2/7] Training GBDT + Optuna + Isotonic Calibration...", flush=True)
    n_trials = min(cfg["classical"]["optuna_trials"], 4) if len(X_tr_aug) > 300_000 else cfg["classical"]["optuna_trials"]
    gbdt = ClassicalGBDTFront(backend=cfg["classical"]["gbdt_backend"], seed=cfg["seeds"][0])
    oof_raw = gbdt.fit(
        X_tr_aug,
        y_tr,
        t_tr,
        X_va_aug,
        y_va,
        n_trials=n_trials,
        n_oof_blocks=cfg["data"]["rolling_cv_blocks"],
        purge_gap_s=cfg["data"]["purge_gap_s"],
    )
    cal = IsotonicCalibrator().fit(gbdt.predict_proba(X_va_aug), y_va)
    p_c_tr = cal.transform(np.where(np.isnan(oof_raw), gbdt.predict_proba(X_tr_aug), oof_raw))
    p_c_va = cal.transform(gbdt.predict_proba(X_va_aug))
    p_c_te = cal.transform(gbdt.predict_proba(X_te_aug))

    # Gate G1: band sweep on validation
    sweep = sweep_band_coverage(
        p_c_va,
        y_va,
        sweep_pct=cfg["band"]["sweep_pct"],
        recall_k_per_10k=cfg["classical"]["recall_at_k_target"],
    )
    with open(artifacts_dir / "band_sweep.json", "w", encoding="utf-8") as f:
        json.dump([s.__dict__ for s in sweep], f, indent=2)

    router = BandRouter().fit(
        p_c_va,
        y_va,
        B_pct=cfg["band"]["B_pct"],
        recall_k_per_10k=cfg["classical"]["recall_at_k_target"],
    )
    in_tr = router.in_band_mask(p_c_tr)
    in_va = router.in_band_mask(p_c_va)
    in_te = router.in_band_mask(p_c_te)
    print(f"[3/7] Band B={cfg['band']['B_pct']}%: train={int(in_tr.sum())} ({int(y_tr[in_tr].sum())} frauds), val={int(in_va.sum())} ({int(y_va[in_va].sum())} frauds), test={int(in_te.sum())} ({int(y_te[in_te].sum())} frauds)", flush=True)

    print("[4/7] Fitting SupCon Encoder & Residual Topology...", flush=True)
    # Encoder & Residual Topology on band
    k = cfg["quantum"]["k"]
    enc = FraudAwareEncoder(
        k=k,
        supcon_weight=cfg["encoder"]["supcon_weight"],
        temperature=cfg["encoder"]["temperature"],
    ).fit(X_tr_aug[in_tr], y_tr[in_tr], epochs=cfg["encoder"]["epochs"], seed=cfg["seeds"][0])
    Z_tr = enc.transform(X_tr_aug[in_tr])
    Z_va = enc.transform(X_va_aug[in_va])
    Z_te = enc.transform(X_te_aug[in_te])

    edges, _ = discover_residual_edges(Z_tr, y_tr[in_tr] - p_c_tr[in_tr], seed=cfg["seeds"][0])
    save_edges_json(edges, artifacts_dir / "edges.json", meta={"dataset": ds_name, "k": k})

    print("[5/7] Optimizing Quantum Circuit Scales & Computing Projected Kernel...", flush=True)
    # Stratified subsample of band train to N <= 800 for SVM & kernel tractability
    y_tr_band_full = y_tr[in_tr]
    sel_b = _stratified_subsample_indices(y_tr_band_full, max_n=800, seed=cfg["seeds"][0])
    Z_tr_svm = Z_tr[sel_b]
    y_tr_svm = y_tr_band_full[sel_b]

    sim = NumpyStatevectorSimulator(n_qubits=k, edges=edges, layers=cfg["quantum"]["layers"])
    scales = optimize_circuit_scales(
        sim, Z_tr_svm, y_tr_svm, gamma=cfg["quantum"]["projected_gamma"], maxiter=cfg["quantum"]["scale_opt_steps"]
    )
    E_tr = sim.expectations(Z_tr_svm, scales=scales, shots=cfg["quantum"]["shots"], seed=cfg["seeds"][0])
    E_va = sim.expectations(Z_va, scales=scales, shots=cfg["quantum"]["shots"], seed=cfg["seeds"][0] + 1)
    E_te = sim.expectations(Z_te, scales=scales, shots=cfg["quantum"]["shots"], seed=cfg["seeds"][0] + 2)

    gamma = cfg["quantum"]["projected_gamma"]
    K_Q_tr = repair_psd(projected_kernel_matrix(E_tr, gamma=gamma))
    K_Q_va = projected_kernel_matrix(E_va, E_tr, gamma=gamma)

    svm = PrecomputedKernelSVM(seed=cfg["seeds"][0]).fit(K_Q_tr, y_tr_svm)
    q_tr = svm.predict_q(K_Q_tr)
    q_va = svm.predict_q(K_Q_va)

    # Stratified audit subset (<= 600 points) for fast exact eigendecomposition
    y_va_band = y_va[in_va]
    sel_v = _stratified_subsample_indices(y_va_band, max_n=600, seed=cfg["seeds"][0] + 10)

    Z_va_aud, y_va_aud, E_va_aud = Z_va[sel_v], y_va_band[sel_v], E_va[sel_v]
    K_Q_va_sq = repair_psd(projected_kernel_matrix(E_va_aud, gamma=gamma))
    K_rbf_va = repair_psd(classical_kernel_matrix(Z_va_aud, kind="rbf", gamma=gamma))
    K_poly_va = repair_psd(classical_kernel_matrix(Z_va_aud, kind="poly", degree=3, gamma=0.1))

    print("[6/7] Running Advantage Audit A1-A6...", flush=True)
    a1 = run_a1_concentration(K_Q_va_sq, K_rbf_va, thresholds["a1_concentration"])
    a2 = run_a2_geometric_difference(K_Q_va_sq, K_rbf_va, K_poly_va, thresholds["a2_geometric_difference"])
    a3 = run_a3_alignment(K_Q_va_sq, K_rbf_va, y_va_aud, thresholds["a3_kernel_target_alignment"])
    a4 = run_a4_surrogate(Z_tr_svm, q_tr, Z_va, q_va, y_va_band, thresholds["a4_surrogate"], gamma=gamma)
    a4["surrogate_model"].save(artifacts_dir / "surrogate.joblib")
    a5 = run_a5_positive_control(K_Q_va_sq, K_rbf_va, thresholds["a5_positive_control"], seed=cfg["seeds"][0])
    a6 = run_a6_noise_sensitivity(
        sim,
        Z_va[: min(len(Z_va), 60)],
        y_va[in_va][: min(len(Z_va), 60)],
        scales,
        thresholds["a6_noise_sensitivity"],
        shot_sweep=cfg["quantum"]["shot_sweep"],
        noise_sweep=cfg["quantum"]["noise_sweep"],
        gamma=gamma,
    )

    verdict = compute_verdict(a1, a2, a3, a4, a5, a6)
    save_audit_json(verdict, artifacts_dir / "audit.json")
    save_audit_json(verdict, artifacts_dir / f"audit_{ds_name}.json")
    generate_audit_html(json.loads((artifacts_dir / "audit.json").read_text()), "reports/audit_report.html")
    generate_audit_html(json.loads((artifacts_dir / "audit.json").read_text()), f"reports/audit_report_{ds_name}.html")
    compute_diagnostics_d1_to_d8(
        sim, Z_va, y_va[in_va], scales, edges, gamma=gamma, out_path=artifacts_dir / "diagnostics.json"
    )

    fus = FusionModel().fit(p_c_va, q_va, in_va, y_va)
    fus.save(artifacts_dir / "alpha.json")

    # Save real held-out test-fold replay table (never synthetic)
    q_te = svm.predict_q(projected_kernel_matrix(E_te, E_tr, gamma=gamma))
    s_te = fus.score(p_c_te, q_te, in_te, audit_state=verdict.state)
    replay_df = pd.DataFrame(
        {
            "transaction_idx": split.test_idx,
            "time": t_all[split.test_idx],
            "y_true": y_te,
            "p_c": p_c_te,
            "in_band": in_te,
            "fused_score": s_te,
            "classical_logit": np.asarray(logit(p_c_te)),
        }
    )
    replay_df.to_parquet(artifacts_dir / "test_replay.parquet", index=False)

    return {"verdict": verdict.state, "summary": verdict.summary}


def run_eval_harness(
    config_path: str = "configs/default.yaml",
    seeds_count: int = 10,
    dataset: str | None = None,
) -> pd.DataFrame:
    """Run matched-budget Arms A-F across seeds and compute paired bootstrap + Wilcoxon."""
    cfg = load_config(config_path)
    ds_name = dataset or cfg["data"]["primary"]
    bundle = _load_bundle(ds_name, cfg["data"]["raw_dir"])
    split = time_ordered_split(
        bundle.df,
        time_col=bundle.time_col,
        label_col=bundle.label_col,
        train_frac=cfg["data"]["split"]["train"],
        val_frac=cfg["data"]["split"]["val"],
        test_frac=cfg["data"]["split"]["test"],
        purge_gap_s=cfg["data"]["purge_gap_s"],
    )

    print(f"[1/7] Loaded {ds_name}: {len(bundle.df)} rows, {split.n_train_fraud}/{split.n_val_fraud}/{split.n_test_fraud} frauds", flush=True)
    X_all = bundle.df[bundle.feature_cols].to_numpy(dtype=np.float32)
    y_all = bundle.df[bundle.label_col].to_numpy(dtype=int)
    t_all = bundle.df[bundle.time_col].to_numpy(dtype=np.float64)
    del bundle  # Free DataFrame memory before scaling & model training

    _, X_tr, X_va, X_te = fit_train_only_scaler(X_all[split.train_idx], X_all[split.val_idx], X_all[split.test_idx])
    assert X_te is not None

    import gc
    Path("reports").mkdir(parents=True, exist_ok=True)
    partial_path = Path(f"reports/results_{ds_name}_partial.parquet")
    if partial_path.exists():
        df_prev = pd.read_parquet(partial_path)
        all_rows = df_prev.to_dict("records")
        done_seeds = set(df_prev["seed"].unique().tolist())
        print(f"[eval:{ds_name}] Resuming from partial checkpoint; completed seeds={sorted(done_seeds)}", flush=True)
    else:
        all_rows = []
        done_seeds = set()

    for idx_s, seed in enumerate(cfg["seeds"][:seeds_count], 1):
        if seed in done_seeds:
            continue
        print(f"[eval:{ds_name}] Running seed {seed} ({idx_s}/{seeds_count})...", flush=True)
        seed_rows = run_six_arms_seed(
            X_tr,
            y_all[split.train_idx],
            t_all[split.train_idx],
            X_va,
            y_all[split.val_idx],
            X_te,
            y_all[split.test_idx],
            dataset_name=ds_name,
            seed=seed,
            B_pct=cfg["band"]["B_pct"],
            k=cfg["quantum"]["k"],
            layers=cfg["quantum"]["layers"],
            shots=cfg["quantum"]["shots"],
        )
        all_rows.extend(seed_rows)
        pd.DataFrame(all_rows).to_parquet(f"reports/results_{ds_name}_partial.parquet", index=False)
        gc.collect()

    df_res = pd.DataFrame(all_rows)
    Path("reports").mkdir(parents=True, exist_ok=True)
    df_res.to_parquet("reports/results.parquet", index=False)
    df_res.to_parquet(f"reports/results_{ds_name}.parquet", index=False)

    # Paired bootstrap on F minus C (PR-AUC) + Wilcoxon Holm
    pr = df_res[df_res["metric"] == "pr_auc"]
    arm_vals = {arm: pr[pr["arm"] == arm].sort_values("seed")["value"].to_numpy() for arm in ("A", "B", "C", "D", "E", "F")}
    boot_fc = paired_bootstrap_ci(arm_vals["F"], arm_vals["C"], n_resamples=cfg["eval"]["bootstrap_resamples"])
    wilc = wilcoxon_holm_comparison(arm_vals["F"], {k_a: v for k_a, v in arm_vals.items() if k_a != "F"})

    with open("reports/eval_summary.json", "w", encoding="utf-8") as f:
        json.dump({"bootstrap_F_minus_C_pr_auc": boot_fc, "wilcoxon_holm": wilc}, f, indent=2)
    with open(f"reports/eval_summary_{ds_name}.json", "w", encoding="utf-8") as f:
        json.dump({"bootstrap_F_minus_C_pr_auc": boot_fc, "wilcoxon_holm": wilc}, f, indent=2)

    return df_res
