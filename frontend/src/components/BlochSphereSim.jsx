import React, { useEffect, useState } from "react";
import { Pause, Play, RefreshCw, Sliders } from "lucide-react";

const API_BASE = "http://127.0.0.1:8000";

function SingleBlochSphere({ label, x = 0, y = 0, z = 1 }) {
  const cx = 75;
  const cy = 75;
  const R = 52;
  const px = cx + R * (y * 0.92 - x * 0.38);
  const py = cy - R * (z * 0.94 - x * 0.28);
  const purity = Math.sqrt(x * x + y * y + z * z);

  return (
    <div className="rounded-xl bg-slate-950/85 border border-slate-800 p-3.5 flex flex-col items-center hover:border-indigo-500/40 transition-all">
      <div className="w-full flex justify-between items-center text-[11px] font-mono mb-1">
        <span className="text-indigo-300 font-bold">{label}</span>
        <span className="text-emerald-400">‖r‖={purity.toFixed(2)}</span>
      </div>
      <svg viewBox="0 0 150 150" className="w-32 h-32">
        <defs>
          <radialGradient id={`sphere-${label}`} cx="38%" cy="32%" r="65%">
            <stop offset="0%" stopColor="rgba(99,102,241,0.28)" />
            <stop offset="100%" stopColor="rgba(15,23,42,0.9)" />
          </radialGradient>
        </defs>
        <circle cx={cx} cy={cy} r={R} fill={`url(#sphere-${label})`} stroke="#334155" strokeWidth="1.2" />
        <ellipse cx={cx} cy={cy} rx={R} ry={R * 0.32} fill="none" stroke="rgba(148,163,184,0.25)" strokeDasharray="3 3" />
        <ellipse cx={cx} cy={cy} rx={R * 0.32} ry={R} fill="none" stroke="rgba(148,163,184,0.2)" strokeDasharray="3 3" />
        <line x1={cx} y1={cy - R} x2={cx} y2={cy + R} stroke="rgba(148,163,184,0.25)" strokeWidth="1" />
        <line x1={cx - R} y1={cy} x2={cx + R} y2={cy} stroke="rgba(148,163,184,0.25)" strokeWidth="1" />
        <text x={cx} y={cy - R - 4} textAnchor="middle" className="fill-slate-400 text-[9px] font-mono">|0⟩</text>
        <text x={cx} y={cy + R + 10} textAnchor="middle" className="fill-slate-400 text-[9px] font-mono">|1⟩</text>
        <line
          x1={cx}
          y1={cy}
          x2={px}
          y2={py}
          stroke="#10b981"
          strokeWidth="2.5"
          strokeLinecap="round"
          style={{ transition: "all 0.35s cubic-bezier(0.16, 1, 0.3, 1)" }}
        />
        <circle
          cx={px}
          cy={py}
          r="4.5"
          fill="#f59e0b"
          stroke="#ffffff"
          strokeWidth="1.2"
          style={{ transition: "all 0.35s cubic-bezier(0.16, 1, 0.3, 1)" }}
        />
      </svg>
      <div className="text-[10px] font-mono text-slate-400 mt-1">
        X:{x.toFixed(2)} Y:{y.toFixed(2)} Z:{z.toFixed(2)}
      </div>
    </div>
  );
}

export default function BlochSphereSim() {
  const [z, setZ] = useState([1.15, 0.72, 2.34, 1.48, 0.91, 2.12, 0.54, 1.88]);
  const [layers, setLayers] = useState(2);
  const [shots, setShots] = useState(4096);
  const [orbiting, setOrbiting] = useState(false);
  const [result, setResult] = useState(null);

  const runSim = async (nextZ = z, nextL = layers, nextS = shots) => {
    try {
      const res = await fetch(`${API_BASE}/v1/quantum/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ z: nextZ, layers: nextL, shots: nextS === 0 ? null : nextS }),
      });
      setResult(await res.json());
    } catch {
      // handled gracefully
    }
  };

  useEffect(() => {
    runSim();
  }, []);

  useEffect(() => {
    if (!orbiting) return;
    const id = setInterval(() => {
      setZ((prev) => {
        const next = prev.map((v, i) => (v + 0.14 * (i % 2 === 0 ? 1 : 0.7)) % Math.PI);
        runSim(next, layers, shots);
        return next;
      });
    }, 450);
    return () => clearInterval(id);
  }, [orbiting, layers, shots]);

  const updateZ = (idx, val) => {
    const next = [...z];
    next[idx] = Number(val);
    setZ(next);
    runSim(next, layers, shots);
  };

  const qubits = result?.qubits || Array.from({ length: 4 }, (_, i) => ({ qubit: `q${i}`, X: 0, Y: 0, Z: 1 }));

  return (
    <div className="studio-card p-6 space-y-5 animate-enter">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-bold">
            Live 3D-Projected Bloch Sphere Simulation
          </span>
          <h3 className="text-lg font-bold text-white mt-0.5">
            Watch Entanglement Mix Single-Qubit States in Real Time
          </h3>
          <p className="text-xs text-slate-400 mt-1 max-w-3xl">
            Each sphere displays the exact reduced Bloch vector (⟨X⟩, ⟨Y⟩, ⟨Z⟩) from our NumPy statevector simulator. Click <strong className="text-emerald-400">AUTO-PRECESS</strong> to animate latent trajectories continuously.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono">
          <button
            onClick={() => setOrbiting((o) => !o)}
            className={`px-3 py-1.5 rounded-lg font-bold flex items-center gap-1.5 cursor-pointer border ${
              orbiting ? "bg-amber-400 text-slate-950 border-amber-300" : "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
            }`}
          >
            {orbiting ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {orbiting ? "PAUSE" : "AUTO-PRECESS"}
          </button>
          {result && (
            <span className="px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-bold">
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
            <option value={1}>L=1 (Diagonal RZZ)</option>
            <option value={2}>L=2 (Entangled)</option>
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
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-4 items-center">
        <div className="space-y-2.5 bg-slate-950/70 p-4 rounded-xl border border-slate-800">
          <div className="text-xs font-bold text-slate-200 flex items-center gap-1.5">
            <Sliders className="w-3.5 h-3.5 text-indigo-400" /> Latent Inputs z₀..z₃
          </div>
          {[0, 1, 2, 3].map((idx) => (
            <div key={idx} className="space-y-1">
              <div className="flex justify-between text-[11px] font-mono">
                <span className="text-slate-400">z[{idx}]</span>
                <span className="text-indigo-300 font-bold">{z[idx].toFixed(2)}</span>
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

        <div className="lg:col-span-4 grid grid-cols-2 sm:grid-cols-4 gap-3">
          {qubits.slice(0, 4).map((q) => (
            <SingleBlochSphere key={q.qubit} label={q.qubit} x={q.X} y={q.Y} z={q.Z} />
          ))}
        </div>
      </div>
    </div>
  );
}
