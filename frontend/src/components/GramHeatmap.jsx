import React, { useMemo, useState } from "react";

export default function GramHeatmap({ gram = [], nFraud = 0 }) {
  const [hoverCell, setHoverCell] = useState(null);
  const n = gram.length;
  const legitCount = n - nFraud;

  const blockStats = useMemo(() => {
    if (!n) return { legitLegit: 0, fraudFraud: 0, cross: 0 };
    let ll = 0, llc = 0, ff = 0, ffc = 0, cr = 0, crc = 0;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        if (i === j) continue;
        const v = gram[i][j];
        const fi = i >= legitCount;
        const fj = j >= legitCount;
        if (!fi && !fj) { ll += v; llc++; }
        else if (fi && fj) { ff += v; ffc++; }
        else { cr += v; crc++; }
      }
    }
    return {
      legitLegit: llc ? ll / llc : 0,
      fraudFraud: ffc ? ff / ffc : 0,
      cross: crc ? cr / crc : 0,
    };
  }, [gram, n, legitCount]);

  if (!n) {
    return <div className="studio-card p-5 text-xs text-slate-400">No Gram matrix data available.</div>;
  }

  const size = 280;
  const cell = size / n;

  const colorFor = (v) => {
    const t = Math.max(0, Math.min(1, v));
    const r = Math.round(15 + t * 84);
    const g = Math.round(23 + t * 165);
    const b = Math.round(42 + t * 199);
    return `rgb(${r},${g},${b})`;
  };

  return (
    <div className="studio-card p-5 space-y-3 animate-enter">
      <div>
        <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-semibold">
          D2 · Projected Kernel Gram Matrix
        </span>
        <h3 className="text-base font-bold text-white">
          Pairwise Quantum Similarity K_Q(x_i, x_j) ({n}×{n})
        </h3>
        <p className="text-xs text-slate-400 mt-0.5">
          Sorted by ground-truth class: Legitimate ({legitCount}) vs Fraud ({nFraud}). Hover any cell to inspect similarity.
        </p>
      </div>

      <div className="flex flex-col sm:flex-row items-center gap-4 pt-1">
        <svg
          viewBox={`0 0 ${size} ${size}`}
          className="w-56 h-56 rounded-xl border border-slate-700 shrink-0"
          onMouseLeave={() => setHoverCell(null)}
        >
          {gram.map((row, i) =>
            row.map((val, j) => (
              <rect
                key={`${i}-${j}`}
                x={j * cell}
                y={i * cell}
                width={cell + 0.35}
                height={cell + 0.35}
                fill={colorFor(val)}
                onMouseEnter={() => setHoverCell({ i, j, val })}
              />
            ))
          )}
          {/* Animated scanline */}
          <line x1="0" y1="0" x2={size} y2="0" stroke="rgba(56,189,248,0.45)" strokeWidth="1.5">
            <animate attributeName="y1" from="0" to={size} dur="4s" repeatCount="indefinite" />
            <animate attributeName="y2" from="0" to={size} dur="4s" repeatCount="indefinite" />
          </line>
          {nFraud > 0 && (
            <>
              <line x1={legitCount * cell} y1={0} x2={legitCount * cell} y2={size} stroke="#f43f5e" strokeWidth="1.5" strokeDasharray="4 3" />
              <line x1={0} y1={legitCount * cell} x2={size} y2={legitCount * cell} stroke="#f43f5e" strokeWidth="1.5" strokeDasharray="4 3" />
            </>
          )}
        </svg>

        <div className="space-y-2 text-xs w-full">
          <div className="grid grid-cols-3 gap-2 font-mono text-center">
            <div className="p-2 rounded-lg bg-slate-950/75 border border-slate-800">
              <div className="text-[9px] text-slate-400">LEGIT-LEGIT</div>
              <div className="text-indigo-300 font-bold">{blockStats.legitLegit.toFixed(3)}</div>
            </div>
            <div className="p-2 rounded-lg bg-slate-950/75 border border-slate-800">
              <div className="text-[9px] text-slate-400">FRAUD-FRAUD</div>
              <div className="text-emerald-400 font-bold">{blockStats.fraudFraud.toFixed(3)}</div>
            </div>
            <div className="p-2 rounded-lg bg-slate-950/75 border border-slate-800">
              <div className="text-[9px] text-slate-400">CROSS-CLASS</div>
              <div className="text-rose-300 font-bold">{blockStats.cross.toFixed(3)}</div>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800">
            {hoverCell ? (
              <>
                <div className="text-[10px] font-mono text-slate-400 uppercase">Inspected Cell</div>
                <div className="font-mono text-white mt-0.5">
                  K[{hoverCell.i}, {hoverCell.j}] ={" "}
                  <span className="text-emerald-400 font-bold">{hoverCell.val.toFixed(4)}</span>
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5">
                  {hoverCell.i >= legitCount ? "Fraud" : "Legitimate"} ×{" "}
                  {hoverCell.j >= legitCount ? "Fraud" : "Legitimate"}
                </div>
              </>
            ) : (
              <div className="text-slate-400">
                Hover over any pixel to inspect K(i, j). Dashed rose lines mark the Fraud block boundary.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
