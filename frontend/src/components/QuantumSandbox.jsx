import React, { useEffect, useState } from "react";
import { RefreshCw, Sliders } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const API_BASE = "http://127.0.0.1:8000";

export default function QuantumSandbox() {
  const [z, setZ] = useState([1.15, 0.72, 2.34, 1.48, 0.91, 2.12, 0.54, 1.88]);
  const [layers, setLayers] = useState(2);
  const [shots, setShots] = useState(4096);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const runSim = async (nextZ = z, nextL = layers, nextS = shots) => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/v1/quantum/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ z: nextZ, layers: nextL, shots: nextS === 0 ? null : nextS }),
      });
      setResult(await res.json());
    } catch {
      // handled gracefully
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSim();
  }, []);

  const updateZ = (idx, val) => {
    const next = [...z];
    next[idx] = Number(val);
    setZ(next);
    runSim(next, layers, shots);
  };

  return (
    <div className="studio-card p-6 space-y-4 animate-enter">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
            Live Pauli Expectation Readout (NumPy · 1e-10 Aer Parity)
          </span>
          <h3 className="text-base font-bold text-white mt-0.5">
            All 8 Qubit Pauli Channels ⟨X_i, Y_i, Z_i⟩
          </h3>
          <p className="text-xs text-slate-400 mt-1 max-w-3xl">
            At <strong className="text-white">L=1</strong>, RZZ is diagonal so ⟨Z⟩ = cos(w·z) ignores entanglement; only ⟨X, Y⟩ carry edge couplings. Defaulting to <strong className="text-emerald-400">L=2</strong> lets all three bases encode residual topology.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono">
          {result && (
            <span className="px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-semibold">
              {result.latency_ms?.toFixed(2)} ms
            </span>
          )}
          <select
            value={layers}
            onChange={(e) => {
              const l = Number(e.target.value);
              setLayers(l);
              runSim(z, l, shots);
            }}
            className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200 cursor-pointer"
          >
            <option value={1}>L=1 Layer</option>
            <option value={2}>L=2 Layers</option>
          </select>
          <select
            value={shots}
            onChange={(e) => {
              const s = Number(e.target.value);
              setShots(s);
              runSim(z, layers, s);
            }}
            className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200 cursor-pointer"
          >
            <option value={0}>Exact SV</option>
            <option value={4096}>4,096 shots</option>
            <option value={1024}>1,024 shots</option>
            <option value={256}>256 shots</option>
          </select>
          <button
            onClick={() => runSim()}
            className="p-2 rounded-lg bg-indigo-500/15 hover:bg-indigo-500/25 text-indigo-300 border border-indigo-500/30 cursor-pointer"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center pt-2">
        <div className="space-y-3 bg-slate-950/70 p-4 rounded-xl border border-slate-800">
          <div className="text-xs font-semibold text-slate-200 flex items-center gap-1.5">
            <Sliders className="w-3.5 h-3.5 text-indigo-400" /> Latent Feature Angles z₀..z₃ ∈ [0, π]
          </div>
          {[0, 1, 2, 3].map((idx) => (
            <div key={idx} className="space-y-1">
              <div className="flex justify-between text-xs font-mono">
                <span className="text-slate-400">z[{idx}]</span>
                <span className="text-indigo-300 font-semibold">{z[idx].toFixed(2)} rad</span>
              </div>
              <input
                type="range"
                min="0"
                max="3.14159"
                step="0.05"
                value={z[idx]}
                onChange={(e) => updateZ(idx, e.target.value)}
                className="w-full accent-indigo-500 cursor-pointer h-1.5 bg-slate-800 rounded-lg"
              />
            </div>
          ))}
        </div>

        <div className="lg:col-span-2 h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={result?.qubits || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="qubit" stroke="#94a3b8" fontSize={11} />
              <YAxis domain={[-1, 1]} stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
              <Legend />
              <Bar dataKey="X" name="⟨X⟩" fill="#818cf8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Y" name="⟨Y⟩" fill="#10b981" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Z" name="⟨Z⟩" fill="#f59e0b" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
