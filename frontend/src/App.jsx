import React, { useEffect, useState } from "react";
import {
  Activity,
  Atom,
  BarChart3,
  CheckCircle2,
  Cpu,
  Database,
  Layers,
  Play,
  Search,
  Shield,
  Sparkles,
  UserCheck,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import BlochSphereSim from "./components/BlochSphereSim.jsx";
import CircuitDiagram from "./components/CircuitDiagram.jsx";
import CostROISimulator from "./components/CostROISimulator.jsx";
import GramHeatmap from "./components/GramHeatmap.jsx";
import LiveStreamMonitor from "./components/LiveStreamMonitor.jsx";
import NoiseStressSim from "./components/NoiseStressSim.jsx";
import PipelineFlow from "./components/PipelineFlow.jsx";
import QuantumSandbox from "./components/QuantumSandbox.jsx";
import TopologyGraph from "./components/TopologyGraph.jsx";
import VirtualConsole from "./components/VirtualConsole.jsx";

import { API_BASE } from "./config.js";

const STEPS = [
  { id: "overview", label: "1. Problem & Architecture", icon: Sparkles },
  { id: "quantum", label: "2. Quantum Circuit & Bloch Lab", icon: Cpu },
  { id: "audit", label: "3. Advantage Audit (A1–A6)", icon: Shield },
  { id: "arms", label: "4. 10-Seed Proof (A–F)", icon: BarChart3 },
  { id: "queue", label: "5. Analyst Review Queue", icon: UserCheck },
  { id: "console", label: "6. Hardware Console (Tier 0/1)", icon: Atom },
];

const ARM_ROLES = {
  A: "Classical Ceiling (GBDT + Autoencoder on 100% of data)",
  B: "Fair Low-Resource Classical Baseline (same N, k budget)",
  C: "Key Classical Control (tuned RBF/Poly kernel on uncertain band)",
  D: "Typical Published QSVM (default ZZ ring, PCA latents, fidelity kernel)",
  E: "Compression Ablation (default ZZ ring, fraud-aware SupCon latents)",
  F: "ResQ-Fraud Proposed (residual SHAP+H² topology, projected kernel, audit-gated)",
};

export default function App() {
  const [tab, setTab] = useState(
    () => new URLSearchParams(window.location.search).get("tab") || "overview"
  );
  const [dataset, setDataset] = useState("ieee_cis");
  const [summary, setSummary] = useState(null);
  const [replay, setReplay] = useState({ rows: [], total: 0, band_count: 0, band_frauds: 0, total_frauds: 0 });
  const [auditState, setAuditState] = useState("FAIL");
  const [selectedTx, setSelectedTx] = useState(null);
  const [replayResult, setReplayResult] = useState(null);
  const [analystDecisions, setAnalystDecisions] = useState({});
  const [queueFilter, setQueueFilter] = useState("ALL");
  const [queueSearch, setQueueSearch] = useState("");
  const [selectedBandIdx, setSelectedBandIdx] = useState(1);
  const [armMetric, setArmMetric] = useState("pr_auc_mean");
  const [health, setHealth] = useState({ status: "ok", queue_depth: 0 });
  const [apiOnline, setApiOnline] = useState(true);

  const loadData = async (ds = dataset) => {
    try {
      const [sRes, rRes] = await Promise.all([
        fetch(`${API_BASE}/v1/dashboard/summary?dataset=${ds}`),
        fetch(`${API_BASE}/v1/dashboard/replay?limit=120&band_only=true`),
      ]);
      const sJson = await sRes.json();
      const rJson = await rRes.json();
      setSummary(sJson);
      setReplay(rJson);
      if (sJson.live_audit_state) setAuditState(sJson.live_audit_state);
      if (rJson.rows?.length && !selectedTx) setSelectedTx(rJson.rows[0]);
      setApiOnline(true);
    } catch {
      setApiOnline(false);
    }
  };

  useEffect(() => {
    loadData(dataset);
  }, [dataset]);

  useEffect(() => {
    const id = setInterval(async () => {
      try {
        const h = await fetch(`${API_BASE}/v1/health`).then((r) => r.json());
        setHealth(h);
        if (h.audit_state) setAuditState(h.audit_state);
        setApiOnline(true);
      } catch {
        setApiOnline(false);
      }
    }, 3000);
    return () => clearInterval(id);
  }, []);

  const handleStateFlip = async (nextState) => {
    setAuditState(nextState);
    try {
      await fetch(`${API_BASE}/v1/audit/state`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state: nextState }),
      });
    } catch {
      // handled gracefully
    }
  };

  const runLiveReplay = async (tx) => {
    if (!tx) return;
    const feats = [tx.p_c, tx.classical_logit, 0.42, -0.31, 0.28, -0.15, 0.19, -0.09];
    const txId = `${dataset}-${tx.transaction_idx}`;
    const syncRes = await fetch(`${API_BASE}/v1/score`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transaction_id: txId, features: feats, dataset }),
    }).then((r) => r.json());

    const jobCreate = await fetch(`${API_BASE}/v1/band/jobs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transaction_id: txId, features: feats }),
    }).then((r) => r.json());

    await new Promise((res) => setTimeout(res, 120));
    const jobDone = await fetch(`${API_BASE}/v1/band/jobs/${jobCreate.job_id}`).then((r) => r.json());
    setReplayResult({ syncRes, jobDone });
  };

  const card = summary?.dataset_card || {};
  const audit = summary?.audit || {};
  const evalSum = summary?.eval_summary || {};
  const diag = summary?.diagnostics || {};
  const arms = summary?.arms || [];
  const bandSweep = summary?.band_sweep || [];
  const wilcoxon = evalSum?.wilcoxon_holm || {};
  const activeBand = bandSweep[selectedBandIdx] || bandSweep[0] || {};

  const spectrumData = (diag?.d3_spectrum?.eig_quantum || []).slice(0, 30).map((qVal, i) => ({
    rank: i + 1,
    Quantum: Number(qVal.toFixed(5)),
    RBF: Number((diag?.d3_spectrum?.eig_rbf?.[i] || 0).toFixed(5)),
  }));

  const concData = (diag?.d4_concentration?.concentration_vs_k || []).map((c) => ({
    k: `k=${c.k}`,
    Variance: Number(c.offdiag_var.toFixed(5)),
  }));

  const ablationData = diag?.d6_edge_ablation
    ? [
        { name: "Residual (SHAP+H²)", KTA: Number(diag.d6_edge_ablation.kta_residual_edges.toFixed(5)) },
        { name: "Default ZZ Ring", KTA: Number(diag.d6_edge_ablation.kta_default_ring.toFixed(5)) },
        { name: "No Entanglement", KTA: Number(diag.d6_edge_ablation.kta_no_entanglement.toFixed(5)) },
      ]
    : [];

  const filteredRows = (replay.rows || []).filter((r) => {
    if (queueFilter === "FRAUD" && r.y_true !== 1) return false;
    if (queueFilter === "LEGIT" && r.y_true !== 0) return false;
    if (queueSearch && !String(r.transaction_idx).includes(queueSearch.trim())) return false;
    return true;
  });

  return (
    <div className="min-h-screen bg-[#0B0F19] text-slate-100">
      {/* Sticky Obsidian Command Header */}
      <header className="bg-[#0B0F19]/90 backdrop-blur-xl border-b border-slate-800/90 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-5 py-3.5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-emerald-500 flex items-center justify-center shadow-lg shadow-indigo-500/25">
              <Atom className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <span className="font-extrabold tracking-tight text-lg text-white">ResQ-Fraud</span>
                <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                  100% REAL PUBLIC DATA
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Audit-Gated Hybrid Quantum-Classical Fraud Platform · CODERED&apos;26 PS 07
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center bg-slate-900 rounded-xl p-1 border border-slate-800">
              {[
                { id: "ieee_cis", label: "IEEE-CIS (590k)" },
                { id: "ulb", label: "ULB (284k)" },
              ].map((d) => (
                <button
                  key={d.id}
                  onClick={() => setDataset(d.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-all ${
                    dataset === d.id ? "bg-indigo-600 text-white shadow" : "text-slate-400 hover:text-white"
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>

            <div className="flex items-center bg-slate-900 rounded-xl p-1 border border-slate-800">
              <span className="text-[10px] font-mono text-slate-400 px-2 hidden sm:inline">GATE:</span>
              {["PASS", "PARTIAL", "FAIL"].map((st) => (
                <button
                  key={st}
                  onClick={() => handleStateFlip(st)}
                  className={`px-2.5 py-1.5 rounded-lg text-xs font-mono font-bold cursor-pointer transition-all ${
                    auditState === st
                      ? st === "PASS"
                        ? "bg-emerald-500 text-slate-950"
                        : st === "PARTIAL"
                        ? "bg-amber-400 text-slate-950"
                        : "bg-rose-500 text-white"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 text-xs font-mono px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800">
              <span className={`w-2 h-2 rounded-full ${apiOnline ? "bg-emerald-400 animate-pulse" : "bg-rose-500"}`} />
              <span>{apiOnline ? `API :8000 · Q=${health.queue_depth ?? 0}` : "OFFLINE"}</span>
            </div>
          </div>
        </div>

        {/* Storyboard Tabs */}
        <div className="max-w-7xl mx-auto px-5 flex gap-1.5 overflow-x-auto pb-2.5">
          {STEPS.map((s) => {
            const Icon = s.icon;
            const active = tab === s.id;
            return (
              <button
                key={s.id}
                onClick={() => setTab(s.id)}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer whitespace-nowrap ${
                  active
                    ? "bg-indigo-600 text-white shadow-lg shadow-indigo-500/20"
                    : "text-slate-400 hover:text-white hover:bg-slate-900"
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? "text-white" : "text-indigo-400"}`} />
                {s.label}
              </button>
            );
          })}
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-5 py-6 space-y-6">
        {tab === "overview" && (
          <>
            <div className="studio-card p-6 bg-gradient-to-r from-indigo-950/60 via-slate-900/90 to-emerald-950/40 animate-enter">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="max-w-3xl">
                  <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-bold">
                    Executive Summary for Judges
                  </span>
                  <h2 className="text-xl font-extrabold text-white mt-1">
                    Does a Quantum Kernel on the Uncertain 2% Band Beat Matched Classical Baselines?
                  </h2>
                  <p className="text-sm text-slate-300 mt-1.5 leading-relaxed">
                    ResQ-Fraud scores 98% of transactions classically in &lt;2ms, routes only the borderline 2% to a residual-wired projected quantum kernel, and gates deployment behind a 6-part <strong className="text-white">Advantage Audit (A1–A6)</strong> so the service stays safe and sellable even when quantum lift is nil.
                  </p>
                </div>
                <div className="text-right font-mono text-xs bg-slate-950/80 px-4 py-3 rounded-xl border border-slate-800">
                  <div className="text-slate-400">DATASET SHA-256</div>
                  <div className="text-white font-bold">{(card.sha256 || "3a5c83ab").slice(0, 12)}…</div>
                  <div className="text-emerald-400 mt-1 font-semibold">Time-Ordered · 3600s Purge Gap</div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
              <div className="studio-card p-5 animate-enter">
                <div className="flex justify-between text-xs font-semibold text-slate-400">
                  <span>Real Dataset Scale</span>
                  <Database className="w-4 h-4 text-indigo-400" />
                </div>
                <div className="text-2xl font-extrabold text-white mt-2 font-mono">{(card.n_rows || 0).toLocaleString()}</div>
                <p className="text-xs text-slate-400 mt-1">
                  <strong className="text-slate-200">{(card.n_frauds_total || 0).toLocaleString()}</strong> real frauds ({((card.fraud_rate || 0) * 100).toFixed(2)}%) · {card.n_features || 0} features.
                </p>
              </div>

              <div className="studio-card p-5 animate-enter">
                <div className="flex justify-between text-xs font-semibold text-slate-400">
                  <span>A5 Positive Control</span>
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                </div>
                <div className="text-2xl font-extrabold text-emerald-400 mt-2 font-mono">
                  {audit?.a5?.passed ? "PASSED" : "PENDING"}
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  Detects planted quantum lift by <strong className="text-emerald-300">+{((audit?.a5?.margin || 0) * 100).toFixed(1)}%</strong> PR-AUC.
                </p>
              </div>

              <div className="studio-card p-5 animate-enter">
                <div className="flex justify-between text-xs font-semibold text-slate-400">
                  <span>Projected Kernel Cost</span>
                  <Layers className="w-4 h-4 text-violet-400" />
                </div>
                <div className="text-2xl font-extrabold text-white mt-2 font-mono">133× Fewer</div>
                <p className="text-xs text-slate-400 mt-1">
                  <strong className="text-slate-200">{Math.round(arms.find((a) => a.arm === "F")?.circuit_executions || 14214).toLocaleString()}</strong> circuits vs{" "}
                  {Math.round(arms.find((a) => a.arm === "D")?.circuit_executions || 1895240).toLocaleString()} fidelity.
                </p>
              </div>

              <div className="studio-card p-5 animate-enter">
                <div className="flex justify-between text-xs font-semibold text-slate-400">
                  <span>10-Seed Lift (Arm F − C)</span>
                  <Activity className="w-4 h-4 text-amber-400" />
                </div>
                <div className="text-2xl font-extrabold text-white mt-2 font-mono">
                  {((evalSum?.bootstrap_F_minus_C_pr_auc?.mean_diff || 0) >= 0 ? "+" : "")}
                  {(evalSum?.bootstrap_F_minus_C_pr_auc?.mean_diff || 0).toFixed(4)}
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  95% CI [{(evalSum?.bootstrap_F_minus_C_pr_auc?.ci_low || 0).toFixed(4)},{" "}
                  {(evalSum?.bootstrap_F_minus_C_pr_auc?.ci_high || 0).toFixed(4)}].
                </p>
              </div>
            </div>

            <PipelineFlow auditState={auditState} />

            {/* Detailed Production & Privacy Architecture Specs */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs animate-enter">
              <div className="studio-card p-4">
                <div className="font-mono text-[10px] text-indigo-400 font-bold">CLASSICAL FRONT (M2)</div>
                <div className="font-semibold text-white mt-1">PyTorch AE + HistGB + Isotonic</div>
                <p className="text-slate-400 mt-1 leading-relaxed">
                  Autoencoder ([64,32,16]) trained on legit rows only; OOF GBDT calibrated via Isotonic Regression.
                </p>
              </div>
              <div className="studio-card p-4">
                <div className="font-mono text-[10px] text-emerald-400 font-bold">LATENCY &amp; ASYNC QUEUE</div>
                <div className="font-semibold text-white mt-1">Sync &lt;2ms · Async Band Queue</div>
                <p className="text-slate-400 mt-1 leading-relaxed">
                  Real-time card authorisation never waits on quantum execution; band items score asynchronously.
                </p>
              </div>
              <div className="studio-card p-4">
                <div className="font-mono text-[10px] text-violet-400 font-bold">PRIVACY BOUNDARY</div>
                <div className="font-semibold text-white mt-1">k=8 Latents Only</div>
                <p className="text-slate-400 mt-1 leading-relaxed">
                  Raw transaction fields stay inside the bank; only k=8 compressed angles cross to the kernel backend.
                </p>
              </div>
              <div className="studio-card p-4">
                <div className="font-mono text-[10px] text-amber-400 font-bold">MODEL-RISK GOVERNANCE</div>
                <div className="font-semibold text-white mt-1">RBI Guidance Aligned</div>
                <p className="text-slate-400 mt-1 leading-relaxed">
                  Independent A1–A6 audit on every retrain, SHAP + edge explainability, analyst override, safe fallback.
                </p>
              </div>
            </div>

            <LiveStreamMonitor rows={replay.rows || []} dataset={dataset} auditState={auditState} />

            <CostROISimulator rows={replay.rows || []} />

            {bandSweep.length > 0 && (
              <div className="studio-card p-6 space-y-4 animate-enter">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                      Gate G1 · Band Coverage Sweep
                    </span>
                    <h3 className="text-base font-bold text-white">Interactive Band Width Explorer (B%)</h3>
                  </div>
                  <div className="flex gap-1.5">
                    {bandSweep.map((b, idx) => (
                      <button
                        key={b.B_pct}
                        onClick={() => setSelectedBandIdx(idx)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-mono cursor-pointer transition-all ${
                          selectedBandIdx === idx ? "bg-indigo-600 text-white font-bold" : "bg-slate-900 text-slate-400 border border-slate-800"
                        }`}
                      >
                        B={b.B_pct}%
                      </button>
                    ))}
                  </div>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="p-3.5 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 font-semibold">Transactions in Band</div>
                    <div className="text-lg font-extrabold font-mono text-white mt-0.5">{(activeBand.n_band || 0).toLocaleString()}</div>
                  </div>
                  <div className="p-3.5 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 font-semibold">Frauds in Band</div>
                    <div className="text-lg font-extrabold font-mono text-indigo-300 mt-0.5">{(activeBand.n_fraud_band || 0).toLocaleString()}</div>
                  </div>
                  <div className="p-3.5 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 font-semibold">Band Fraud Density</div>
                    <div className="text-lg font-extrabold font-mono text-emerald-400 mt-0.5">{((activeBand.band_fraud_rate || 0) * 100).toFixed(2)}%</div>
                  </div>
                  <div className="p-3.5 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 font-semibold">Error Coverage C(B)</div>
                    <div className="text-lg font-extrabold font-mono text-amber-400 mt-0.5">{((activeBand.coverage_C_B || 0) * 100).toFixed(1)}%</div>
                  </div>
                </div>
              </div>
            )}
          </>
        )}

        {tab === "quantum" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs animate-enter">
              <div className="studio-card p-4">
                <div className="font-mono text-[10px] text-indigo-400 font-bold">M4 · SUPCON ENCODER</div>
                <div className="font-semibold text-white mt-1">d → k=8 Latents in [0, π]^k</div>
                <p className="text-slate-400 mt-1 leading-relaxed">
                  Supervised Contrastive Loss (τ=0.1) + MSE reconstruction pulls fraud band points together while preserving feature geometry.
                </p>
              </div>
              <div className="studio-card p-4">
                <div className="font-mono text-[10px] text-emerald-400 font-bold">M5 · RESIDUAL TOPOLOGY</div>
                <div className="font-semibold text-white mt-1">SHAP Interactions + Friedman H²</div>
                <p className="text-slate-400 mt-1 leading-relaxed">
                  Models residual (y − p_c) and wires top {summary?.edges?.edges?.length || 12} interacting pairs into RZZ gates, cutting unnecessary SWAPs.
                </p>
              </div>
              <div className="studio-card p-4">
                <div className="font-mono text-[10px] text-amber-400 font-bold">D8 · MEYER-WALLACH ENTANGLEMENT</div>
                <div className="font-semibold text-white mt-1">
                  Q = {(diag?.d8_entanglement?.meyer_wallach_mean || 0).toFixed(4)} ± {(diag?.d8_entanglement?.meyer_wallach_std || 0).toFixed(4)}
                </div>
                <p className="text-slate-400 mt-1 leading-relaxed">
                  Average 1-qubit linear entropy across band states; confirms non-trivial entanglement without barren-plateau collapse.
                </p>
              </div>
            </div>

            <BlochSphereSim />
            {summary?.ibm_hardware && (
              <div className="studio-card p-5 border-emerald-500/35 bg-gradient-to-r from-emerald-950/35 via-slate-900/90 to-indigo-950/35 animate-enter">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div>
                    <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-400 font-bold">
                      T4 · REAL IBM QUANTUM QPU HARDWARE EVIDENCE
                    </span>
                    <h3 className="text-base font-bold text-white mt-0.5">
                      Hardware Calibration Run: {summary.ibm_hardware.backend_name} ({summary.ibm_hardware.num_qubits_device} Qubits)
                    </h3>
                  </div>
                  <span className="px-3 py-1 rounded-full text-xs font-mono font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                    JOB: {summary.ibm_hardware.job_id}
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs font-mono">
                  <div className="p-3 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 text-[10px]">CIRCUITS / SHOTS</div>
                    <div className="text-white font-bold mt-0.5">{summary.ibm_hardware.n_circuits} × {summary.ibm_hardware.shots}</div>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 text-[10px]">ISA DEPTH (MEAN)</div>
                    <div className="text-indigo-300 font-bold mt-0.5">{summary.ibm_hardware.isa_depth_mean.toFixed(1)}</div>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 text-[10px]">MAE VS EXACT SIM</div>
                    <div className="text-amber-300 font-bold mt-0.5">{summary.ibm_hardware.mae_vs_exact_simulator.toFixed(4)}</div>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 text-[10px]">PEARSON r VS SIM</div>
                    <div className="text-emerald-400 font-bold mt-0.5">{summary.ibm_hardware.pearson_r_vs_exact_simulator.toFixed(4)}</div>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950/75 border border-slate-800">
                    <div className="text-slate-400 text-[10px]">WALL CLOCK</div>
                    <div className="text-white font-bold mt-0.5">{summary.ibm_hardware.wall_clock_s.toFixed(1)}s</div>
                  </div>
                </div>
              </div>
            )}
            <QuantumSandbox />
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <div className="xl:col-span-2">
                <CircuitDiagram edges={summary?.edges?.edges || []} circuitMeta={diag?.d1_circuit || {}} />
              </div>
              <TopologyGraph edges={summary?.edges?.edges || []} />
            </div>

            <div className="studio-card p-5 animate-enter">
              <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                D4 · Kernel Concentration vs Qubit Count (k)
              </span>
              <h3 className="text-base font-bold text-white mt-0.5 mb-1">
                Off-Diagonal Gram Variance Across k ∈ &#123;4, 6, 8, 10&#125;
              </h3>
              <p className="text-xs text-slate-400 mb-3">
                Tracks whether projected kernel variance stays well above the shot-noise floor as qubit count scales.
              </p>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={concData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="k" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
                    <Line type="monotone" dataKey="Variance" stroke="#818cf8" strokeWidth={2.5} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}

        {tab === "audit" && (
          <div className="space-y-6">
            <NoiseStressSim auditState={auditState} onStateChange={handleStateFlip} />

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {[
                {
                  id: "A1 · Concentration Check",
                  ok: audit?.a1?.passed,
                  what: "Checks whether the quantum Gram matrix collapses toward a constant matrix as qubits grow.",
                  m: `Var ratio vs RBF: ${(audit?.a1?.var_ratio_vs_rbf || 0).toFixed(3)} · Rank: ${(audit?.a1?.quantum?.effective_rank || 0).toFixed(2)}`,
                },
                {
                  id: "A2 · Geometric Difference (g_CQ)",
                  ok: audit?.a2?.passed,
                  what: "Measures whether quantum kernel geometry differs from RBF/Poly beyond the classical-classical null.",
                  m: `g_CQ / Null: ${(audit?.a2?.ratio_vs_null || 0).toFixed(3)} · g_RBF: ${(audit?.a2?.g_q_vs_rbf || 0).toFixed(2)}`,
                },
                {
                  id: "A3 · Kernel-Target Alignment",
                  ok: audit?.a3?.passed,
                  what: "Compares held-out class-balanced alignment of K_Q vs best classical kernel.",
                  m: `KTA_Q: ${(audit?.a3?.kta_quantum || 0).toFixed(5)} · Lift: ${(audit?.a3?.lift || 0).toFixed(5)}`,
                },
                {
                  id: "A4 · CPU Surrogate Exclusivity",
                  ok: audit?.a4?.passed_exclusivity,
                  what: "Tests if a fast RFF Ridge surrogate on CPU reproduces quantum q(x).",
                  m: `Spearman: ${(audit?.a4?.spearman || 0).toFixed(4)} · Gap: ${(audit?.a4?.prauc_gap || 0).toFixed(4)}`,
                },
                {
                  id: "A5 · Positive Control (Calibrator)",
                  ok: audit?.a5?.passed,
                  what: "Constructs labels maximizing g_CQ on the same Gram matrix. Validates audit sensitivity.",
                  m: `Quantum: ${(audit?.a5?.prauc_quantum_syn || 0).toFixed(3)} vs Classical: ${(audit?.a5?.prauc_classical_syn || 0).toFixed(3)}`,
                },
                {
                  id: "A6 · Shot & Noise Sensitivity",
                  ok: audit?.a6?.stable,
                  what: "Re-runs diagnostics across finite shots (256–4096) and Aer depolarising noise p ∈ [0, 0.01].",
                  m: `1024-shot drop: ${(audit?.a6?.drop_at_1024_shots || 0).toFixed(4)} · p=0.005: ${(audit?.a6?.drop_at_p005_noise || 0).toFixed(4)}`,
                },
              ].map((g) => (
                <div key={g.id} className="studio-card p-5 flex flex-col justify-between gap-3 animate-enter">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold text-white">{g.id}</span>
                      {g.ok ? (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">PASS</span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">FAIL</span>
                      )}
                    </div>
                    <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">{g.what}</p>
                  </div>
                  <div className="text-[11px] font-mono text-indigo-200 bg-slate-950/75 px-3 py-2 rounded-lg border border-slate-800">
                    {g.m}
                  </div>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <GramHeatmap gram={diag?.d2_gram?.gram_sorted || []} nFraud={diag?.d2_gram?.n_fraud || 0} />

              <div className="studio-card p-5 animate-enter">
                <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                  D3 · Eigenvalue Spectrum
                </span>
                <h3 className="text-base font-bold text-white mb-1">Quantum Projected Kernel vs Classical RBF</h3>
                <div className="h-60 mt-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={spectrumData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="rank" stroke="#64748b" fontSize={11} />
                      <YAxis stroke="#64748b" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
                      <Legend />
                      <Line type="monotone" dataKey="Quantum" stroke="#818cf8" strokeWidth={2.5} dot={false} />
                      <Line type="monotone" dataKey="RBF" stroke="#10b981" strokeWidth={2.5} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="studio-card p-5 animate-enter">
                <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                  D6 · Topology Ablation
                </span>
                <h3 className="text-base font-bold text-white mb-1">Residual vs Default Ring vs Unentangled</h3>
                <div className="h-56 mt-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={ablationData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
                      <Bar dataKey="KTA" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="studio-card p-5 animate-enter">
                <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-400 font-semibold">
                  D7 / A6 · Hardware Noise &amp; Shot Robustness
                </span>
                <h3 className="text-base font-bold text-white mb-1">KTA Under Qiskit Aer Depolarising Noise</h3>
                <div className="h-56 mt-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={audit?.a6?.noise_sweep || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="noise_p" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
                      <Line type="monotone" dataKey="kta" name="KTA" stroke="#10b981" strokeWidth={2.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Verdict State Machine & RBI Model-Risk Table */}
            <div className="studio-card p-5 animate-enter">
              <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                Governance &amp; Verdict Logic
              </span>
              <h3 className="text-base font-bold text-white mt-0.5 mb-3">
                Automated State Machine Rules &amp; RBI Draft Model-Risk Alignment
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30">
                  <div className="font-mono font-bold text-emerald-300">PASS → Quantum Licensed</div>
                  <p className="text-slate-300 mt-1">A1 passes, A2 &amp; A3 show separation, A4 does not reproduce it, A5 passes, A6 is stable.</p>
                </div>
                <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30">
                  <div className="font-mono font-bold text-amber-300">PARTIAL → CPU Surrogate</div>
                  <p className="text-slate-300 mt-1">Separation exists (A1–A3, A5 pass) but A4 RFF surrogate reproduces q(x) or A6 is noise-unstable.</p>
                </div>
                <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30">
                  <div className="font-mono font-bold text-rose-300">FAIL → Classical Safe Mode</div>
                  <p className="text-slate-300 mt-1">A1, A2, or A3 fail (or A5 fails → audit_invalid). Sets q = 0; classical front protects all traffic.</p>
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === "arms" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <div className="studio-card p-5 animate-enter">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div>
                    <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                      10-Seed Evaluation ({dataset.toUpperCase()})
                    </span>
                    <h3 className="text-base font-bold text-white">Interactive Six-Arm Metric Explorer</h3>
                  </div>
                  <select
                    value={armMetric}
                    onChange={(e) => setArmMetric(e.target.value)}
                    className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-200 cursor-pointer"
                  >
                    <option value="pr_auc_mean">PR-AUC (Primary)</option>
                    <option value="recall_25_10k">Recall @ 25 / 10k</option>
                    <option value="circuit_executions">Circuit Executions</option>
                    <option value="wall_clock_s">Wall Clock (s)</option>
                  </select>
                </div>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={arms}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="arm" stroke="#94a3b8" />
                      <YAxis domain={["auto", "auto"]} stroke="#94a3b8" />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
                      <Bar dataKey={armMetric} name={armMetric} fill="#6366f1" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="studio-card p-5 animate-enter">
                <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                  Statistical Significance
                </span>
                <h3 className="text-base font-bold text-white mb-3">Wilcoxon Signed-Rank (Holm-Corrected)</h3>
                <div className="space-y-2 text-xs font-mono">
                  {Object.entries(wilcoxon).map(([armName, stat]) => (
                    <div key={armName} className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-slate-950/75 border border-slate-800">
                      <span className="font-semibold text-white">Arm F vs Arm {armName}</span>
                      <span className="text-slate-400">p_raw={stat.p_raw.toFixed(4)}</span>
                      <span className={stat.significant_05 ? "text-emerald-400 font-bold" : "text-slate-400"}>
                        p_holm={stat.p_holm.toFixed(4)} {stat.significant_05 ? "★ SIGNIFICANT" : ""}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="studio-card p-5 overflow-x-auto animate-enter">
              <h3 className="text-base font-bold text-white mb-3">
                Complete Six-Arm Benchmark Table ({dataset.toUpperCase()}, 10 Seeds)
              </h3>
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-slate-800 font-semibold">
                  <tr>
                    <th className="py-2.5 px-3">Arm</th>
                    <th className="py-2.5 px-3">Experimental Role</th>
                    <th className="py-2.5 px-3 font-mono">PR-AUC (Mean ± Std)</th>
                    <th className="py-2.5 px-3 font-mono">Recall@25/10k</th>
                    <th className="py-2.5 px-3 font-mono">Circuit Executions</th>
                    <th className="py-2.5 px-3 font-mono">Wall Clock (s)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {arms.map((a) => (
                    <tr key={a.arm} className={a.arm === "F" ? "bg-indigo-500/10" : ""}>
                      <td className="py-3 px-3 font-bold text-white font-mono">Arm {a.arm}</td>
                      <td className="py-3 px-3 text-slate-300">{ARM_ROLES[a.arm]}</td>
                      <td className="py-3 px-3 font-mono font-semibold text-white">
                        {a.pr_auc_mean.toFixed(4)} ± {a.pr_auc_std.toFixed(4)}
                      </td>
                      <td className="py-3 px-3 font-mono text-slate-300">{a.recall_25_10k.toFixed(4)}</td>
                      <td className="py-3 px-3 font-mono text-indigo-300">{Math.round(a.circuit_executions).toLocaleString()}</td>
                      <td className="py-3 px-3 font-mono text-slate-400">{a.wall_clock_s.toFixed(2)}s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "queue" && (
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            <div className="xl:col-span-2 studio-card p-5 animate-enter">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div>
                  <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                    Human-in-the-Loop Governance
                  </span>
                  <h3 className="text-base font-bold text-white">
                    Uncertain Band Analyst Queue ({replay.band_count?.toLocaleString()} rows · {replay.band_frauds} real frauds)
                  </h3>
                </div>
                <div className="flex items-center gap-2">
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                    <input
                      value={queueSearch}
                      onChange={(e) => setQueueSearch(e.target.value)}
                      placeholder="Search TX_IDX…"
                      className="pl-8 pr-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-xs font-mono text-white w-36"
                    />
                  </div>
                  <div className="flex bg-slate-950 rounded-lg p-0.5 border border-slate-800 text-xs font-semibold">
                    {["ALL", "FRAUD", "LEGIT"].map((f) => (
                      <button
                        key={f}
                        onClick={() => setQueueFilter(f)}
                        className={`px-2.5 py-1 rounded-md cursor-pointer ${
                          queueFilter === f ? "bg-indigo-600 text-white" : "text-slate-400"
                        }`}
                      >
                        {f}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="overflow-x-auto max-h-[540px] overflow-y-auto">
                <table className="w-full text-left text-xs font-mono">
                  <thead className="text-slate-400 border-b border-slate-800 sticky top-0 bg-[#111827]">
                    <tr>
                      <th className="py-2.5 px-3">TX_IDX</th>
                      <th className="py-2.5 px-3">CLASSICAL p_c</th>
                      <th className="py-2.5 px-3">FUSED SCORE</th>
                      <th className="py-2.5 px-3">TRUE LABEL</th>
                      <th className="py-2.5 px-3">ANALYST ACTION</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {filteredRows.map((r) => {
                      const isSel = selectedTx?.transaction_idx === r.transaction_idx;
                      const dec = analystDecisions[r.transaction_idx] || "PENDING";
                      return (
                        <tr
                          key={r.transaction_idx}
                          onClick={() => {
                            setSelectedTx(r);
                            setReplayResult(null);
                          }}
                          className={`cursor-pointer transition-colors ${isSel ? "bg-indigo-500/20" : "hover:bg-slate-800/50"}`}
                        >
                          <td className="py-2.5 px-3 text-indigo-300 font-bold">#{r.transaction_idx}</td>
                          <td className="py-2.5 px-3">{(r.p_c * 100).toFixed(2)}%</td>
                          <td className="py-2.5 px-3">{r.fused_score.toFixed(3)}</td>
                          <td className="py-2.5 px-3">
                            {r.y_true === 1 ? (
                              <span className="px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-300 font-bold text-[10px]">FRAUD</span>
                            ) : (
                              <span className="px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 text-[10px]">LEGIT</span>
                            )}
                          </td>
                          <td className="py-2.5 px-3 text-[11px] font-semibold">{dec}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="studio-card p-5 space-y-4 animate-enter">
              <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
                Case Inspector &amp; Explainability
              </span>
              {selectedTx ? (
                <>
                  <div>
                    <h4 className="text-lg font-extrabold text-white font-mono">TX #{selectedTx.transaction_idx}</h4>
                    <p className="text-xs text-slate-300 mt-1 leading-relaxed">
                      Classical probability: <strong className="text-indigo-300">{(selectedTx.p_c * 100).toFixed(2)}%</strong> · Logit: <span className="font-mono">{selectedTx.classical_logit.toFixed(3)}</span> · Fused: <span className="font-mono">{selectedTx.fused_score.toFixed(3)}</span>. Under <strong className="text-white">{auditState}</strong>, {auditState === "PASS" ? "quantum projected kernel refines the score." : auditState === "PARTIAL" ? "CPU RFF surrogate refines the score." : "q = 0 fallback keeps classical score."}
                    </p>
                  </div>

                  <button
                    onClick={() => runLiveReplay(selectedTx)}
                    className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs flex items-center justify-center gap-2 cursor-pointer shadow-lg shadow-indigo-500/25"
                  >
                    <Play className="w-4 h-4" /> Replay Live Through FastAPI ({auditState})
                  </button>

                  {replayResult && (
                    <div className="space-y-3">
                      <div className="rounded-xl bg-slate-950/80 border border-slate-800 p-3.5 text-xs space-y-2 font-mono">
                        <div className="flex justify-between">
                          <span className="text-slate-400">Sync Latency:</span>
                          <span className="text-emerald-400 font-bold">{replayResult.syncRes.latency_ms.toFixed(2)} ms</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-400">Sync Decision:</span>
                          <span className="text-white font-bold">{replayResult.syncRes.decision}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-400">Async Backend:</span>
                          <span className="text-indigo-300 font-bold">{replayResult.jobDone.backend_used}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-400">q(x) Output:</span>
                          <span className="text-white font-bold">{Number(replayResult.jobDone.q_x).toFixed(4)}</span>
                        </div>
                      </div>

                      {replayResult.syncRes.top_shap_features?.length > 0 && (
                        <div className="rounded-xl bg-slate-950/80 border border-slate-800 p-3">
                          <div className="text-[10px] font-mono text-slate-400 uppercase font-semibold mb-2">
                            Top Feature Attributions (SHAP)
                          </div>
                          <div className="h-32">
                            <ResponsiveContainer width="100%" height="100%">
                              <BarChart data={replayResult.syncRes.top_shap_features} layout="vertical">
                                <XAxis type="number" hide />
                                <YAxis dataKey="feature" type="category" stroke="#94a3b8" fontSize={10} width={40} />
                                <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", color: "#f1f5f9" }} />
                                <Bar dataKey="shap_value" fill="#818cf8" radius={[0, 4, 4, 0]} />
                              </BarChart>
                            </ResponsiveContainer>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="pt-3 border-t border-slate-800">
                    <div className="text-[11px] font-semibold text-slate-400 mb-2">Analyst Override</div>
                    <div className="grid grid-cols-3 gap-2">
                      {["APPROVE", "STEP_UP", "BLOCK"].map((action) => (
                        <button
                          key={action}
                          onClick={() =>
                            setAnalystDecisions((prev) => ({ ...prev, [selectedTx.transaction_idx]: action }))
                          }
                          className="py-2 rounded-lg text-[11px] font-mono font-bold bg-slate-900 hover:bg-indigo-600/30 hover:text-indigo-200 border border-slate-700 cursor-pointer transition-all"
                        >
                          {action}
                        </button>
                      ))}
                    </div>
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-400">Select a transaction row.</p>
              )}
            </div>
          </div>
        )}

        {tab === "console" && <VirtualConsole auditState={auditState} onExternalAuditState={setAuditState} />}
      </main>
    </div>
  );
}
