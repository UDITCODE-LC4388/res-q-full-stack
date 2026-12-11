import React, { useState } from "react";
import { Cpu, GitBranch, Atom, Zap, ShieldCheck, CheckCircle2, AlertTriangle, ShieldAlert, Info } from "lucide-react";

const STATE_INFO = {
  PASS: {
    pill: "bg-emerald-500/15 text-emerald-300 border-emerald-400/40",
    dot: "bg-emerald-400",
    beam: "#10b981",
    title: "PASS · Quantum Branch Licensed",
    summary:
      "All 6 Advantage Audit checks passed. Uncertain-band transactions (2% of traffic) route asynchronously to the residual-wired projected quantum kernel while 98% clear classically in <2ms.",
  },
  PARTIAL: {
    pill: "bg-amber-500/15 text-amber-300 border-amber-400/40",
    dot: "bg-amber-400",
    beam: "#f59e0b",
    title: "PARTIAL · Classical CPU Surrogate Active",
    summary:
      "Audit A4/A6 detected that a Random Fourier Feature (RFF) ridge model reproduces the quantum kernel. ResQ-Fraud serves q_surr(x) on CPU with zero QPU cost or queue wait.",
  },
  FAIL: {
    pill: "bg-rose-500/15 text-rose-300 border-rose-400/40",
    dot: "bg-rose-400",
    beam: "#f43f5e",
    title: "FAIL · Classical-Only Safe Mode (q = 0)",
    summary:
      "Honest negative result: the quantum kernel showed no lift over tuned classical kernels on this dataset. The quantum branch is safely gated off (q = 0) and authorisation runs uninterrupted.",
  },
};

const STAGES = [
  {
    id: "ingest",
    step: "Step 1",
    title: "Real Transaction",
    subtitle: "Time-ordered · 0 leakage",
    icon: Zap,
    accent: "text-indigo-300 bg-indigo-500/15 border-indigo-400/30",
    detail: "Raw features + explicit categoricals (IEEE-CIS) are scaled strictly on historical training data. Zero future leakage or synthetic rows.",
  },
  {
    id: "classical",
    step: "Step 2",
    title: "Classical Front",
    subtitle: "GBDT + Autoencoder e(x)",
    icon: Cpu,
    accent: "text-sky-300 bg-sky-500/15 border-sky-400/30",
    detail: "A PyTorch Autoencoder trained only on legitimate rows outputs reconstruction error e(x). A calibrated GBDT scores [x, e(x)] in <2ms.",
  },
  {
    id: "router",
    step: "Step 3",
    title: "Band Router",
    subtitle: "2% Uncertain Margin",
    icon: GitBranch,
    accent: "text-violet-300 bg-violet-500/15 border-violet-400/30",
    detail: "98% of transactions are confident and exit immediately. Only the borderline 2% (τ_lo ≤ p_c ≤ τ_hi) enter the second-opinion queue.",
  },
  {
    id: "audit",
    step: "Step 4",
    title: "Audit Gate (A1–A6)",
    subtitle: "PASS / PARTIAL / FAIL",
    icon: Atom,
    accent: "text-emerald-300 bg-emerald-500/15 border-emerald-400/30",
    detail: "Every retrain runs 6 statistical & hardware-noise checks to verify whether the quantum kernel adds genuine, non-emulable value.",
  },
  {
    id: "fusion",
    step: "Step 5",
    title: "Fusion & Review",
    subtitle: "s = logit(p_c) + α·q(x)",
    icon: ShieldCheck,
    accent: "text-amber-300 bg-amber-500/15 border-amber-400/30",
    detail: "Second-opinion score q(x) refines the analyst review queue ranking asynchronously. Real-time authorisation never waits on QPU.",
  },
];

export default function PipelineFlow({ auditState }) {
  const [activeStage, setActiveStage] = useState("router");
  const info = STATE_INFO[auditState] || STATE_INFO.FAIL;
  const currentStage = STAGES.find((s) => s.id === activeStage) || STAGES[0];

  return (
    <div className="studio-card p-6 space-y-5 animate-enter">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
            Animated Signal Architecture · Click any stage
          </span>
          <h3 className="text-lg font-bold text-white mt-0.5">
            How ResQ-Fraud Routes Transactions Safely
          </h3>
        </div>
        <div className={`px-3.5 py-1.5 rounded-full border text-xs font-semibold flex items-center gap-2 ${info.pill}`}>
          <span className={`w-2 h-2 rounded-full ${info.dot} animate-ping`} />
          {info.title}
        </div>
      </div>

      {/* Animated SVG Signal Packets */}
      <svg viewBox="0 0 1000 28" className="w-full h-5 hidden md:block">
        <path id="sigPath" d="M 40 14 L 960 14" stroke="rgba(148,163,184,0.2)" strokeWidth="2" fill="none" />
        <path d="M 40 14 L 960 14" stroke={info.beam} strokeWidth="2" fill="none" className="animate-dash" />
        <circle r="4.5" fill={info.beam}>
          <animateMotion dur="2.6s" repeatCount="indefinite" path="M 40 14 L 960 14" />
        </circle>
        <circle r="3.5" fill="#818cf8">
          <animateMotion dur="2.6s" begin="1.3s" repeatCount="indefinite" path="M 40 14 L 960 14" />
        </circle>
      </svg>

      <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
        {STAGES.map((st) => {
          const Icon = st.icon;
          const isSelected = activeStage === st.id;
          return (
            <button
              key={st.id}
              onClick={() => setActiveStage(st.id)}
              className={`text-left p-4 rounded-xl border transition-all duration-200 cursor-pointer ${
                isSelected
                  ? "border-indigo-400 bg-indigo-500/15 shadow-lg shadow-indigo-500/10"
                  : "border-slate-700/70 bg-slate-900/60 hover:bg-slate-800/80 hover:border-slate-600"
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className={`p-1.5 rounded-lg border ${st.accent}`}>
                  <Icon className="w-4 h-4" />
                </span>
                <span className="text-[10px] font-mono text-slate-400 uppercase">{st.step}</span>
              </div>
              <div className="text-sm font-bold text-white">{st.title}</div>
              <div className="text-xs text-slate-400 mt-0.5">{st.subtitle}</div>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl bg-slate-900/80 border border-slate-700/70 p-4 flex items-start gap-3">
          <Info className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" />
          <div>
            <div className="text-xs font-bold text-white">{currentStage.title} — Technical Detail</div>
            <p className="text-xs text-slate-300 mt-1 leading-relaxed">{currentStage.detail}</p>
          </div>
        </div>

        <div className="rounded-xl bg-slate-950/80 border border-slate-700/70 p-4 flex items-start gap-3">
          {auditState === "PASS" && <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />}
          {auditState === "PARTIAL" && <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />}
          {auditState === "FAIL" && <ShieldAlert className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />}
          <div>
            <div className="text-xs font-bold text-white">Active Gate Behaviour ({auditState})</div>
            <p className="text-xs text-slate-300 mt-1 leading-relaxed">{info.summary}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
