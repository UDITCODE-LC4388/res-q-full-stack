"""ResQ-Fraud Executive Dashboard: Live Audit State, Replay Queue, D1-D8 Diagnostics & 6-Arm Benchmark."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="ResQ-Fraud · Quantum-Classical Fraud & Advantage Audit",
    page_icon="🛡️",
    layout="wide",
)

API_URL = st.sidebar.text_input("FastAPI Endpoint", "http://localhost:8000")
ARTIFACTS_DIR = Path("artifacts")
REPORTS_DIR = Path("reports")

dataset_choice = st.sidebar.selectbox("Dataset", ["ulb", "ieee_cis"], index=0)
audit_file = ARTIFACTS_DIR / f"audit_{dataset_choice}.json"
if not audit_file.exists():
    audit_file = ARTIFACTS_DIR / "audit.json"
default_state = "PASS"
if audit_file.exists():
    default_state = json.loads(audit_file.read_text()).get("state", "PASS")

st.sidebar.markdown("### Audit State Control (Live Fallback Demo)")
states = ["PASS", "PARTIAL", "FAIL"]
selected_state = st.sidebar.radio(
    "Active Audit State",
    states,
    index=states.index(default_state) if default_state in states else 0,
)
if st.sidebar.button("Apply Audit State to Live API"):
    try:
        r = requests.post(f"{API_URL}/v1/audit/state", json={"state": selected_state}, timeout=2.0)
        if r.status_code == 200:
            st.sidebar.success(f"API switched to {selected_state}")
        else:
            st.sidebar.warning(f"API returned {r.status_code}")
    except Exception as exc:
        st.sidebar.info(f"API offline ({exc}); previewing {selected_state} locally.")

STATE_COLORS = {
    "PASS": ("#16a34a", "Quantum branch licensed (projected kernel active on uncertain band)"),
    "PARTIAL": ("#d97706", "Surrogate mode (CPU RFF surrogate serves q(x); zero QPU dependency)"),
    "FAIL": ("#dc2626", "Classical-only fallback (q(x) = 0; real-time authorisation unaffected)"),
}
color, desc = STATE_COLORS[selected_state]
st.markdown(
    f"""
    <div style="padding:1rem 1.5rem;border-radius:10px;background:{color};color:white;margin-bottom:1rem;">
      <h2 style="margin:0;">ResQ-Fraud · Advantage Audit State: {selected_state}</h2>
      <p style="margin:0.25rem 0 0 0;opacity:0.95;">{desc}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2, tab3 = st.tabs([
    "1. Live Review Queue & Residual Topology",
    "2. Advantage Audit (A1–A6) & Diagnostics (D1–D8)",
    "3. Six-Arm Benchmark (A–F) & Statistics",
])

with tab1:
    st.subheader("Held-Out Real Transaction Review Queue")
    replay_path = ARTIFACTS_DIR / "test_replay.parquet"
    if replay_path.exists():
        df_rep = pd.read_parquet(replay_path)
        band_only = st.checkbox("Show Uncertain Band Only (in_band == True)", value=True)
        view_df = df_rep[df_rep["in_band"]] if band_only else df_rep
        view_df = view_df.sort_values("fused_score", ascending=False).head(50)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Held-Out Rows", f"{len(df_rep):,}")
        m2.metric("Band Rows", f"{int(df_rep['in_band'].sum()):,}")
        m3.metric("Band Frauds", f"{int(df_rep.loc[df_rep['in_band'], 'y_true'].sum())}")
        m4.metric("Total Test Frauds", f"{int(df_rep['y_true'].sum())}")

        st.dataframe(view_df, use_container_width=True)

        if st.button("Replay Top Band Item Through Live FastAPI"):
            if not view_df.empty:
                row = view_df.iloc[0]
                feat_vec = [float(row["p_c"]), float(row["classical_logit"]), 0.1, -0.2, 0.3, 0.0, 0.2, -0.1]
                try:
                    res = requests.post(
                        f"{API_URL}/v1/score",
                        json={"transaction_id": f"ulb-{int(row['transaction_idx'])}", "features": feat_vec},
                        timeout=2.0,
                    ).json()
                    job = requests.post(
                        f"{API_URL}/v1/band/jobs",
                        json={"transaction_id": f"ulb-{int(row['transaction_idx'])}", "features": feat_vec},
                        timeout=2.0,
                    ).json()
                    st.json({"sync_score": res, "async_band_job": job})
                except Exception as exc:
                    st.warning(f"Start FastAPI (`make serve`) to replay live: {exc}")
    else:
        st.info("Run `resqfraud train` on real data to populate `artifacts/test_replay.parquet`.")

    edges_path = ARTIFACTS_DIR / "edges.json"
    if edges_path.exists():
        edges_data = json.loads(edges_path.read_text())
        edges = edges_data.get("edges", [])
        st.markdown(f"**Residual Topology (`edges.json`)**: {len(edges)} edges selected via SHAP + Friedman $H^2$")
        k_nodes = max([max(e) for e in edges] + [7]) + 1
        angles = np.linspace(0, 2 * np.pi, k_nodes, endpoint=False)
        pos = {i: (np.cos(angles[i]), np.sin(angles[i])) for i in range(k_nodes)}
        fig_net = go.Figure()
        for u, v in edges:
            fig_net.add_trace(
                go.Scatter(
                    x=[pos[u][0], pos[v][0]],
                    y=[pos[u][1], pos[v][1]],
                    mode="lines",
                    line=dict(width=2.5, color="#6366f1"),
                    showlegend=False,
                )
            )
        fig_net.add_trace(
            go.Scatter(
                x=[pos[i][0] for i in range(k_nodes)],
                y=[pos[i][1] for i in range(k_nodes)],
                mode="markers+text",
                text=[f"q{i}" for i in range(k_nodes)],
                textposition="top center",
                marker=dict(size=16, color="#0f172a"),
                showlegend=False,
            )
        )
        fig_net.update_layout(height=360, xaxis=dict(visible=False), yaxis=dict(visible=False))
        st.plotly_chart(fig_net, use_container_width=True)

with tab2:
    st.subheader("Advantage Audit A1–A6 & Circuit Diagnostics D1–D8")
    if audit_file.exists():
        audit_data = json.loads(audit_file.read_text())
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Verdict", audit_data.get("state", "N/A"))
        c2.metric("A2 g_CQ vs Null Ratio", f"{audit_data.get('a2', {}).get('ratio_vs_null', 0.0):.3f}")
        c3.metric("A3 KTA Lift", f"{audit_data.get('a3', {}).get('lift', 0.0):+.5f}")
        c4.metric("A5 Positive Control Margin", f"{audit_data.get('a5', {}).get('margin', 0.0):+.3f}")

        a6 = audit_data.get("a6", {})
        col_a, col_b = st.columns(2)
        if a6.get("shot_sweep"):
            col_a.plotly_chart(
                px.line(pd.DataFrame(a6["shot_sweep"]), x="shots", y="kta", markers=True, title="D7/A6: KTA vs Shot Budget (S)"),
                use_container_width=True,
            )
        if a6.get("noise_sweep"):
            col_b.plotly_chart(
                px.line(pd.DataFrame(a6["noise_sweep"]), x="noise_p", y="kta", markers=True, title="D7/A6: KTA vs Depolarising Noise (p)"),
                use_container_width=True,
            )

    diag_path = ARTIFACTS_DIR / "diagnostics.json"
    if diag_path.exists():
        diag = json.loads(diag_path.read_text())
        col1, col2 = st.columns(2)
        if "d2_gram" in diag:
            col1.plotly_chart(
                px.imshow(diag["d2_gram"]["gram_sorted"], title="D2: Projected Kernel Gram Matrix (Sorted by Class)", color_continuous_scale="Viridis"),
                use_container_width=True,
            )
        if "d3_spectrum" in diag:
            eig_q = diag["d3_spectrum"]["eig_quantum"]
            eig_c = diag["d3_spectrum"]["eig_rbf"]
            df_spec = pd.DataFrame({"rank": range(1, len(eig_q) + 1), "Quantum Projected": eig_q, "Classical RBF": eig_c})
            col2.plotly_chart(
                px.line(df_spec, x="rank", y=["Quantum Projected", "Classical RBF"], log_y=True, title="D3: Gram Eigenvalue Spectrum"),
                use_container_width=True,
            )
        col3, col4 = st.columns(2)
        if "d4_concentration" in diag:
            col3.plotly_chart(
                px.line(pd.DataFrame(diag["d4_concentration"]["concentration_vs_k"]), x="k", y="offdiag_var", markers=True, log_y=True, title="D4: Off-Diagonal Variance vs Qubits (k)"),
                use_container_width=True,
            )
        if "d6_edge_ablation" in diag:
            d6_df = pd.DataFrame([
                {"Topology": "Residual (SHAP+H2)", "KTA": diag["d6_edge_ablation"]["kta_residual_edges"]},
                {"Topology": "Default ZZ Ring", "KTA": diag["d6_edge_ablation"]["kta_default_ring"]},
                {"Topology": "No Entanglement", "KTA": diag["d6_edge_ablation"]["kta_no_entanglement"]},
            ])
            col4.plotly_chart(px.bar(d6_df, x="Topology", y="KTA", title="D6: Edge Topology Ablation"), use_container_width=True)

with tab3:
    st.subheader(f"Matched-Budget Six-Arm Comparison (Arms A–F) · {dataset_choice.upper()}")
    res_path = REPORTS_DIR / f"results_{dataset_choice}.parquet"
    if not res_path.exists():
        res_path = REPORTS_DIR / "results.parquet"
    if res_path.exists():
        df_res = pd.read_parquet(res_path)
        pr = df_res[df_res["metric"] == "pr_auc"]
        if not pr.empty:
            st.plotly_chart(
                px.box(pr, x="arm", y="value", color="arm", points="all", title=f"PR-AUC Across Seeds (Arms A–F · {dataset_choice.upper()})"),
                use_container_width=True,
            )
        summary_tbl = df_res.groupby(["arm", "metric"])["value"].agg(["mean", "std"]).reset_index()
        st.dataframe(summary_tbl, use_container_width=True)

    eval_sum_path = REPORTS_DIR / f"eval_summary_{dataset_choice}.json"
    if not eval_sum_path.exists():
        eval_sum_path = REPORTS_DIR / "eval_summary.json"
    if eval_sum_path.exists():
        st.markdown("### Pre-Registered Paired Statistics (F vs C & Wilcoxon-Holm)")
        st.json(json.loads(eval_sum_path.read_text()))
