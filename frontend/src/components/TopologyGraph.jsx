import React, { useState } from "react";

export default function TopologyGraph({ edges = [] }) {
  const [hovered, setHovered] = useState(null);
  const k = Math.max(8, ...edges.flat().map((n) => n + 1), 8);
  const cx = 160;
  const cy = 140;
  const r = 98;

  const nodes = Array.from({ length: k }, (_, i) => {
    const angle = (2 * Math.PI * i) / k - Math.PI / 2;
    return { id: i, x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) };
  });

  const deg = (id) => edges.filter(([u, v]) => u === id || v === id).length;

  return (
    <div className="studio-card p-5 flex flex-col justify-between animate-enter">
      <div>
        <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-400 font-semibold">
          M5 · Residual Coupling Graph
        </span>
        <h3 className="text-base font-bold text-white mt-0.5">
          Data-Driven Qubit Wiring (edges.json)
        </h3>
        <p className="text-xs text-slate-400 mt-1 leading-relaxed">
          Animated pulses trace the top {edges.length} SHAP + Friedman H² residual couplings wired into RZZ gates. Hover any qubit to isolate its neighborhood.
        </p>
      </div>

      <div className="flex items-center justify-center my-2">
        <svg viewBox="0 0 320 280" className="w-full max-w-[275px]">
          <circle cx={cx} cy={cy} r={r} fill="none" stroke="rgba(148,163,184,0.18)" strokeDasharray="4 4" />
          {edges.map(([u, v], idx) => {
            const active = hovered === null || hovered === u || hovered === v;
            const hi = hovered === u || hovered === v;
            const pathD = `M ${nodes[u].x} ${nodes[u].y} L ${nodes[v].x} ${nodes[v].y}`;
            return (
              <g key={idx}>
                <line
                  x1={nodes[u].x}
                  y1={nodes[u].y}
                  x2={nodes[v].x}
                  y2={nodes[v].y}
                  stroke={hi ? "#10b981" : "#6366f1"}
                  strokeWidth={hi ? 2.6 : 1.5}
                  strokeOpacity={active ? 0.85 : 0.14}
                  className={hi ? "animate-dash" : "transition-all duration-200"}
                />
                {active && (
                  <circle r={hi ? 3.5 : 2.2} fill={hi ? "#34d399" : "#818cf8"}>
                    <animateMotion dur={`${1.6 + (idx % 4) * 0.35}s`} repeatCount="indefinite" path={pathD} />
                  </circle>
                )}
              </g>
            );
          })}

          {nodes.map((n) => {
            const isHover = hovered === n.id;
            return (
              <g
                key={n.id}
                onMouseEnter={() => setHovered(n.id)}
                onMouseLeave={() => setHovered(null)}
                className="cursor-pointer"
              >
                <circle
                  cx={n.x}
                  cy={n.y}
                  r={isHover ? 16 : 13}
                  fill={isHover ? "#4f46e5" : "#0f172a"}
                  stroke={isHover ? "#10b981" : "#818cf8"}
                  strokeWidth="2"
                  style={{ transition: "all 0.2s ease" }}
                />
                <text
                  x={n.x}
                  y={n.y + 4}
                  textAnchor="middle"
                  className="fill-white text-[10px] font-mono font-bold pointer-events-none"
                >
                  q{n.id}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="text-xs font-mono text-indigo-300 bg-slate-950/75 rounded-xl px-3.5 py-2.5 border border-slate-800">
        {hovered !== null
          ? `Qubit q${hovered}: ${deg(hovered)} residual RZZ couplings`
          : `${k} qubits · ${edges.length} residual RZZ edges · Hover any qubit`}
      </div>
    </div>
  );
}
