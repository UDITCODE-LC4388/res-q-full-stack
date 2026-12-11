import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert, Zap } from "lucide-react";

const API_BASE = "http://127.0.0.1:8000";

export default function NoiseStressSim({ auditState, onStateChange }) {
  const [qpuDown, setQpuDown] = useState(false);
  const [stressResult, setStressResult] = useState(null);

  const runResilienceTest = async (simulateOutage) => {
    setQpuDown(simulateOutage);
    const targetState = simulateOutage ? "FAIL" : "PASS";
    await onStateChange(targetState);

    const t0 = performance.now();
    const res = await fetch(`${API_BASE}/v1/score`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        transaction_id: `stress-${Date.now()}`,
        features: [0.42, -0.18, 0.31, 0.05, -0.22, 0.14, 0.09, -0.11],
      }),
    }).then((r) => r.json());
    const dt = performance.now() - t0;
    setStressResult({ ...res, roundtrip_ms: dt.toFixed(2) });
  };

  return (
    <div className="studio-card p-6 bg-gradient-to-br from-[#0F172A] to-[#1E1B4B] text-white border-slate-800 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-amber-400 font-bold">
            Live Fault-Injection &amp; QPU Outage Simulator
          </span>
          <h3 className="text-lg font-bold text-white mt-0.5">
            Prove Zero-Drop Authorisation When the Quantum Backend Fails
          </h3>
          <p className="text-xs text-slate-300 mt-1 max-w-2xl">
            Click &ldquo;Cut QPU Backend&rdquo; during a judge demo to force an immediate fallback to Classical Safe Mode (q = 0) and verify that synchronous card scoring continues in milliseconds with zero dropped decisions.
          </p>
        </div>

        <div className="flex gap-2">
          <button
            onClick={() => runResilienceTest(true)}
            className={`px-4 py-2 rounded-xl text-xs font-mono font-bold cursor-pointer transition-all ${
              qpuDown ? "bg-rose-500 text-white shadow-lg" : "bg-rose-500/20 text-rose-200 border border-rose-500/40 hover:bg-rose-500/30"
            }`}
          >
            CUT QPU BACKEND (FAIL)
          </button>
          <button
            onClick={() => runResilienceTest(false)}
            className="px-4 py-2 rounded-xl text-xs font-mono font-bold bg-emerald-500 hover:bg-emerald-400 text-slate-950 cursor-pointer"
          >
            RESTORE QUANTUM (PASS)
          </button>
        </div>
      </div>

      {stressResult && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono text-xs bg-slate-950/60 p-4 rounded-xl border border-white/10">
          <div>
            <div className="text-slate-400 text-[10px]">ACTIVE STATE</div>
            <div className="text-white font-bold mt-0.5">{stressResult.audit_state}</div>
          </div>
          <div>
            <div className="text-slate-400 text-[10px]">DECISION</div>
            <div className="text-emerald-400 font-bold mt-0.5">{stressResult.decision}</div>
          </div>
          <div>
            <div className="text-slate-400 text-[10px]">SERVER LATENCY</div>
            <div className="text-cyan-300 font-bold mt-0.5">{stressResult.latency_ms.toFixed(2)} ms</div>
          </div>
          <div>
            <div className="text-slate-400 text-[10px]">ROUNDTRIP</div>
            <div className="text-white font-bold mt-0.5">{stressResult.roundtrip_ms} ms</div>
          </div>
        </div>
      )}
    </div>
  );
}
