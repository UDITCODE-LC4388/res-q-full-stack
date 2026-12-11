import React, { useState } from "react";
import { Play, Pause } from "lucide-react";

export default function CircuitDiagram({ edges = [], circuitMeta = {} }) {
  const [activeLayer, setActiveLayer] = useState(0);
  const [runningPulse, setRunningPulse] = useState(true);
  const [selectedGate, setSelectedGate] = useState(null);
  const k = circuitMeta.n_qubits || 8;
  const layers = circuitMeta.layers || 2;
  const shownEdges = edges.slice(0, 8);
  const wireY = (q) => 28 + q * 28;
  const height = 36 + k * 28;

  return (
    <div className="studio-card p-5 space-y-3 animate-enter">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
            D1 · Quantum Feature Map Ansatz (Interactive &amp; Animated)
          </span>
          <h3 className="text-base font-bold text-white">
            RY + Residual RZZ Circuit (k={k} qubits, L={layers} layers)
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Watch statevector wavepackets propagate through single-qubit RY rotations and residual RZZ entanglers. Click any gate to inspect its unitary &amp; cost.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono">
          <button
            onClick={() => setRunningPulse((p) => !p)}
            className={`px-2.5 py-1 rounded-lg flex items-center gap-1 cursor-pointer border ${
              runningPulse ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40" : "bg-slate-900 text-slate-400 border-slate-700"
            }`}
          >
            {runningPulse ? <Pause className="w-3 h-3" /> : <Play className="w-3 h-3" />}
            {runningPulse ? "PULSE ON" : "PAUSED"}
          </button>
          <span className="px-2.5 py-1 rounded-lg bg-slate-900 text-slate-300 border border-slate-700">
            Depth: {circuitMeta.depth || 13}
          </span>
          <div className="flex bg-slate-900 rounded-lg p-0.5 border border-slate-700">
            {Array.from({ length: layers }, (_, l) => (
              <button
                key={l}
                onClick={() => setActiveLayer(l)}
                className={`px-2.5 py-0.5 rounded-md cursor-pointer transition-all ${
                  activeLayer === l ? "bg-indigo-600 text-white font-bold" : "text-slate-400 hover:text-white"
                }`}
              >
                L{l + 1}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="overflow-x-auto bg-slate-950/75 rounded-xl p-3 border border-slate-800">
        <svg viewBox={`0 0 680 ${height}`} className="w-full min-w-[540px]">
          {Array.from({ length: k }, (_, q) => (
            <g key={q}>
              <text x="8" y={wireY(q) + 4} className="fill-indigo-300 text-[11px] font-mono font-semibold">
                |q{q}⟩
              </text>
              <line x1="44" y1={wireY(q)} x2="635" y2={wireY(q)} stroke="rgba(148,163,184,0.25)" strokeWidth="1.5" />
              {runningPulse && (
                <circle r="3.5" fill="#22d3ee">
                  <animateMotion dur={`${2.2 + (q % 3) * 0.25}s`} repeatCount="indefinite" path={`M 44 ${wireY(q)} L 635 ${wireY(q)}`} />
                </circle>
              )}
              <g
                onClick={() =>
                  setSelectedGate({
                    name: `RY(w_${activeLayer},${q} · z_${q})`,
                    unitary: "exp(-i · θ/2 · Y)",
                    detail: `Encodes SupCon latent z_${q} ∈ [0, π] on qubit q${q} in layer L${activeLayer + 1}.`,
                  })
                }
                className="cursor-pointer"
              >
                <rect x="70" y={wireY(q) - 10} width="60" height="20" rx="5" fill="rgba(99,102,241,0.22)" stroke="#818cf8" strokeWidth="1.2" />
                <text x="100" y={wireY(q) + 3.5} textAnchor="middle" className="fill-indigo-200 text-[9.5px] font-mono font-semibold">
                  RY(w·z{q})
                </text>
              </g>
              <rect x="574" y={wireY(q) - 10} width="56" height="20" rx="5" fill="rgba(16,185,129,0.18)" stroke="#34d399" strokeWidth="1.2" />
              <text x="602" y={wireY(q) + 3.5} textAnchor="middle" className="fill-emerald-200 text-[9px] font-mono font-semibold">
                ⟨X,Y,Z⟩
              </text>
            </g>
          ))}

          {shownEdges.map(([u, v], idx) => {
            const x = 164 + idx * 50;
            const y1 = wireY(u);
            const y2 = wireY(v);
            return (
              <g
                key={idx}
                onClick={() =>
                  setSelectedGate({
                    name: `RZZ(w_e · z_${u} · z_${v})`,
                    unitary: "exp(-i · θ/2 · Z⊗Z)",
                    detail: `Residual-wired entanglement between q${u} and q${v} discovered via SHAP interactions + Friedman H².`,
                  })
                }
                className="cursor-pointer"
              >
                <line x1={x} y1={y1} x2={x} y2={y2} stroke="#10b981" strokeWidth="1.8" className="animate-dash" />
                {runningPulse && (
                  <circle r="3" fill="#34d399">
                    <animateMotion dur="1.1s" repeatCount="indefinite" path={`M ${x} ${y1} L ${x} ${y2}`} />
                  </circle>
                )}
                <circle cx={x} cy={y1} r="4.5" fill="#10b981" />
                <circle cx={x} cy={y2} r="4.5" fill="#10b981" />
                <rect x={x - 16} y={(y1 + y2) / 2 - 8} width="32" height="16" rx="4" fill="#0f172a" stroke="#34d399" strokeWidth="1.2" />
                <text x={x} y={(y1 + y2) / 2 + 3} textAnchor="middle" className="fill-emerald-200 text-[8px] font-mono font-bold">
                  RZZ
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {selectedGate && (
        <div className="rounded-xl bg-slate-950/80 border border-indigo-500/35 px-4 py-2.5 text-xs font-mono flex flex-wrap items-center justify-between gap-2 animate-enter">
          <div>
            <span className="text-indigo-300 font-bold">{selectedGate.name}</span>{" "}
            <span className="text-emerald-300">[{selectedGate.unitary}]</span> —{" "}
            <span className="text-slate-300 font-sans">{selectedGate.detail}</span>
          </div>
          <button onClick={() => setSelectedGate(null)} className="text-slate-400 hover:text-white cursor-pointer">
            ✕
          </button>
        </div>
      )}
    </div>
  );
}
